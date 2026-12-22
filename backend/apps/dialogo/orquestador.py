"""Orquestador del diálogo: de la pregunta del estudiante a una respuesta validada.

Flujo (docs/03-arquitectura/modulos.md, módulo Diálogo):

1. Clasificar la pregunta (NLU) o tomar el intent/ficha que eligió el estudiante.
2. Completar una entidad que se había pedido (p. ej. «la 3» tras «¿qué fase?»).
3. Elegir la vía con el router por confianza.
4. Responder: determinista, desambiguación, RAG o derivación.
5. Validar los datos críticos de la respuesta RAG contra las fichas citadas.
6. Registrar la consulta sin datos personales.

La respuesta se arma completa y se valida **antes** de enviarse; el streaming
del canal es solo de presentación (ADR-0006).
"""

import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.analitica import services as analitica
from apps.conocimiento.models import Ficha, Intent
from apps.generacion import services as generacion
from apps.generacion.proveedores.base import ErrorProveedor, ResultadoLLM
from apps.generacion.proveedores.local import LLMExtractivo
from apps.nlu import services as nlu
from apps.recuperacion import services as recuperacion
from apps.sistema.models import Configuracion
from apps.validacion import services as validacion

from . import contexto, respaldos, respuestas, titulacion
from .models import Conversacion
from .router import Umbrales, Via, elegir_via

INTENT_DERIVAR = "GEN_derivar_humano"
RE_CODIGO = re.compile(r"\b[A-Z]{3}_[A-Z0-9_]*[A-Z]\d{2}\b")


@dataclass
class Respuesta:
    texto: str
    via: Via
    intent: str = ""
    confianza: float = 0.0
    fichas: list[dict] = field(default_factory=list)
    opciones: list[dict] = field(default_factory=list)
    derivada: bool = False
    motivo: str = ""
    validacion_fallida: bool = False
    no_respaldados: list[str] = field(default_factory=list)
    proceso_id: int | None = None
    tokens_entrada: int = 0
    tokens_salida: int = 0
    tokens_embedding: int = 0
    consulta_id: int | None = None
    traza: dict = field(default_factory=dict)


class Orquestador:
    def __init__(self, registrar: bool = True):
        self.registrar = registrar
        self.cfg = Configuracion.actual()
        self.umbrales = Umbrales.desde_configuracion(self.cfg)

    # ---------------------------------------------------------------- entrada
    def responder(
        self,
        sesion: uuid.UUID | str,
        mensaje: str,
        intent_elegido: str | None = None,
        ficha_elegida: str | None = None,
    ) -> Respuesta:
        inicio = time.monotonic()
        with transaction.atomic():
            conv, _ = Conversacion.objects.select_for_update().get_or_create(sesion=sesion)
            if timezone.now() - conv.actualizada > timedelta(minutes=30):
                conv.ficha_actual = None
                conv.proceso_actual = None
                conv.intent_pendiente = ""
                conv.entidades = {}
                conv.intentos_fallidos = 0
            respuesta = self._resolver(conv, mensaje, intent_elegido, ficha_elegida)
            contexto.enriquecer(respuesta.fichas)
            conv.mensajes += 1
            conv.save()

        if self.registrar:
            consulta = analitica.registrar(
                sesion=conv.sesion,
                proceso_id=respuesta.proceso_id,
                pregunta=mensaje,
                respuesta=respuesta.texto,
                intent=respuesta.intent,
                confianza=round(respuesta.confianza, 4),
                via=respuesta.via.value,
                fichas_citadas=[f["codigo"] for f in respuesta.fichas],
                derivada=respuesta.derivada,
                validacion_fallida=respuesta.validacion_fallida,
                datos_no_respaldados=respuesta.no_respaldados,
                motivo=respuesta.motivo,
                tokens_entrada=respuesta.tokens_entrada,
                tokens_salida=respuesta.tokens_salida,
                tokens_embedding=respuesta.tokens_embedding,
                costo_usd=generacion.costo_usd(
                    respuesta.tokens_entrada, respuesta.tokens_salida, respuesta.tokens_embedding
                ),
                latencia_ms=int((time.monotonic() - inicio) * 1000),
            )
            respuesta.consulta_id = consulta.id
        return respuesta

    # ------------------------------------------------------------- decisión
    def _resolver(self, conv, mensaje, intent_elegido, ficha_elegida) -> Respuesta:
        texto = nlu.normalizar_consulta(mensaje)
        if not ficha_elegida and not intent_elegido:
            if aspecto := respaldos.aspecto_pago(texto):
                return self._rag(conv, mensaje, nlu.clasificar(mensaje), aspecto=aspecto)
            consulta_practicas = conv.entidades.pop("consulta_practicas", None)
            if consulta_practicas and re.fullmatch(
                r"(?:me refiero a (?:la )?)?"
                r"(?:convalidacion(?: de practicas)?(?: por experiencia laboral)?"
                r"|experiencia laboral|practicas regulares)",
                texto,
            ):
                destino = consulta_practicas["regular" if "regulares" in texto else "convalidacion"]
                if ficha := self._ficha_publicada(destino):
                    campo = "requisitos" if destino == "CPP_E01" else "pasos" if destino == "CPP_E03" else None
                    return self._responder_ficha(conv, ficha, None, 1.0, campo)
            if contexto.pregunta_horas_ppp(texto, conv.ficha_actual):
                if ficha := self._ficha_publicada("PPP_E00"):
                    intent = Intent.objects.filter(nombre="PPP_info_general", activo=True).first()
                    return self._responder_ficha(
                        conv,
                        ficha,
                        intent,
                        1.0,
                        texto_breve=respuestas.horas_practicas(ficha.version_publicada.contenido),
                    )
            from apps.analitica.models import Aprendizaje

            if conv.entidades.pop("asesores", False) and texto in ("si", "no", "si tengo", "no tengo"):
                ficha = self._ficha_publicada("TES_F02" if texto.startswith("si") else "TES_F01")
                if ficha:
                    return self._responder_ficha(conv, ficha, None, 1.0)
            if re.search(r"que cambi[oó]|cambios (?:en|del)|version anterior|reglamento anterior", texto):
                comparacion = contexto.historial(texto, conv)
                if comparacion:
                    contenido, fuente = comparacion
                    return Respuesta(texto=contenido, via=Via.DETERMINISTA, fichas=[fuente], confianza=1.0)
            if texto in {
                "quiero sacar mi titulo",
                "quiero titularme",
                "como me titulo",
                "titulo profesional",
                "quiero mi titulo",
            }:
                conv.ficha_actual = None
                conv.intent_pendiente = ""
                conv.entidades = {"modalidad": True}
                return Respuesta(
                    texto="¿Por qué modalidad desea obtener el título profesional?",
                    via=Via.ACLARACION,
                    opciones=[
                        {"etiqueta": "Sustentación de tesis", "ficha": "TES_F00"},
                        {"etiqueta": "Suficiencia profesional", "ficha": "TSP_F00"},
                    ],
                )
            if conv.entidades.get("modalidad"):
                conv.entidades = {}
                codigo = "TES_F00" if "tesis" in texto else "TSP_F00" if "suficiencia" in texto else None
                if codigo and (ficha := self._ficha_publicada(codigo)):
                    if codigo == "TES_F00" and "asesor" in texto:
                        conv.ficha_actual = ficha
                        conv.entidades = {"asesores": True}
                        return Respuesta(
                            texto="¿Ya tiene la resolución de ambos asesores y su informe de conformidad?",
                            via=Via.ACLARACION,
                            opciones=[
                                {"etiqueta": "Sí, ver requisitos del objetante", "ficha": "TES_F02"},
                                {"etiqueta": "No, revisar designación", "ficha": "TES_F01"},
                            ],
                        )
                    return self._responder_ficha(conv, ficha, None, 1.0)
            pendiente = conv.entidades.pop("consulta_titulo", None)
            jurados_tsp = conv.entidades.pop("jurados_tsp", None)
            if jurados_tsp:
                etapa = nlu.extraer_entidades(texto).get("fase")
                if re.fullmatch(r"(?:me refiero a |son )?(?:los jurados (?:del|de) )?(?:el |del )?plan", texto):
                    etapa = 2
                elif re.fullmatch(
                    r"(?:me refiero a |son )?(?:los jurados (?:del|de) )?(?:el |del )?informe final", texto
                ):
                    etapa = 4
                if etapa in (2, 4) and (ficha := self._ficha_publicada(f"TSP_F{etapa:02}")):
                    campo = jurados_tsp.get("campo") if isinstance(jurados_tsp, dict) else None
                    return self._responder_ficha(conv, ficha, None, 1.0, campo)
            modalidad = titulacion.modalidad(texto)
            eleccion = titulacion.eleccion_modalidad(texto) if pendiente else None
            if pendiente and (
                eleccion
                or re.fullmatch(
                    r"(?:tesis|(?:trabajo de )?suficiencia profesional) (?:el |del |los jurados del |los )?"
                    r"(?:plan|informe final|jurados revisores del informe final|presustentacion)",
                    texto,
                )
            ):
                texto = pendiente + " " + texto
            anterior = conv.ficha_actual.codigo[:3] if conv.ficha_actual_id else None
            pregunta_oficio = bool(
                re.search(r"\b(?:quien|atiende|emite|oficina|area)\b", texto)
                and re.search(r"\boficio\b.*\bresolucion\b|\bresolucion\b.*\boficio\b", texto)
            )
            if (modalidad == "TES" or (modalidad is None and anterior in (None, "TES") and pregunta_oficio)) and (
                pregunta_oficio or "cuantas fases" in texto
            ):
                if ficha := self._ficha_publicada("TES_F00"):
                    breve = respuestas.ficha_general_tesis(ficha.version_publicada.contenido, atencion=pregunta_oficio)
                    if breve:
                        if modalidad is None and anterior is None:
                            breve = f"Si se refiere a la titulación por tesis:\n\n{breve}"
                        nombre = "TES_seguimiento" if pregunta_oficio else "TES_info_general"
                        intent = Intent.objects.filter(nombre=nombre, activo=True).first()
                        return self._responder_ficha(conv, ficha, intent, 1.0, texto_breve=breve)
            if pendiente and "fotos" in pendiente and re.fullmatch(r"(?:para (?:el )?)?bachiller(?:ato)?", texto):
                if ficha := self._ficha_publicada("BAC_P02"):
                    return self._responder_ficha(conv, ficha, None, 1.0, "requisitos")
            if re.search(r"\bfotos?\b", texto) and re.search(r"\b(?:piden|necesito|presento|llevo)\b", texto):
                anterior = conv.ficha_actual.codigo[:3] if conv.ficha_actual_id else None
                if not modalidad and not re.search(r"\b(?:bachiller|practicas|traslado|convalidacion)\b", texto):
                    if anterior in titulacion.MODALIDADES:
                        modalidad = anterior
                    elif anterior == "BAC":
                        if ficha := self._ficha_publicada("BAC_P02"):
                            return self._responder_ficha(conv, ficha, None, 1.0, "requisitos")
                    elif anterior is None:
                        conv.entidades = {"consulta_titulo": analitica.enmascarar(texto)}
                        return Respuesta(
                            texto="¿Las fotos son para bachiller, título por tesis o suficiencia profesional?",
                            via=Via.ACLARACION,
                            opciones=[
                                {"etiqueta": nombre, "mensaje": nombre}
                                for nombre in ("Bachiller", *titulacion.MODALIDADES.values())
                            ],
                        )
            resumen = contexto.resumen_documentado(texto)
            if resumen:
                codigos, campo, nombre_intent = resumen
                fichas = [self._ficha_publicada(codigo) for codigo in codigos]
                if all(fichas):
                    intent = Intent.objects.filter(nombre=nombre_intent, activo=True).first()
                    respuestas_seccion = [self._responder_ficha(conv, ficha, intent, 1.0, campo) for ficha in fichas]
                    resultado = respuestas_seccion[0]
                    resultado.texto = "\n\n".join(r.texto for r in respuestas_seccion)
                    resultado.fichas = [fuente for r in respuestas_seccion for fuente in r.fichas]
                    conv.ficha_actual = None
                    return resultado
            if re.search(r"\b(dirijo|dirigida)\b.*solicitud.*convalid", texto) and not re.search(
                r"practic|laboral|traslado|cursos", texto
            ):
                return Respuesta(
                    texto="¿Se refiere a convalidar prácticas por experiencia laboral o cursos por traslado?",
                    via=Via.ACLARACION,
                    opciones=[
                        {"etiqueta": "Prácticas por experiencia", "ficha": "CPP_E01"},
                        {"etiqueta": "Traslado interno", "ficha": "TRA_I04"},
                        {"etiqueta": "Traslado externo", "ficha": "TRA_X04"},
                    ],
                )
            if re.search(r"\bpracticas\b", texto) and (
                "no se que me toca" in texto
                or (
                    contexto.seccion(texto) == "requisitos"
                    and not re.search(r"carta|plan|informe|final|inicio|empez|fase|etapa|empresa|convalid", texto)
                )
            ):
                return Respuesta(
                    texto="¿En qué etapa está: carta de presentación, plan o informe final de prácticas?",
                    via=Via.ACLARACION,
                    opciones=[
                        {"etiqueta": "Carta de presentación", "ficha": "PPP_E01"},
                        {"etiqueta": "Plan", "ficha": "PPP_E02"},
                        {"etiqueta": "Informe final", "ficha": "PPP_E04"},
                    ],
                )
            if re.fullmatch(r"(?:el )?informe", texto) and not modalidad:
                conv.entidades = {"consulta_titulo": analitica.enmascarar(texto)}
                return Respuesta(
                    texto="¿Quiere consultar los informes de tesis o de suficiencia profesional?",
                    via=Via.ACLARACION,
                    opciones=[
                        {"etiqueta": "Tesis", "mensaje": "Tesis"},
                        {"etiqueta": "Suficiencia profesional", "mensaje": "Suficiencia profesional"},
                    ],
                )
            if (pendiente in {"informe", "el informe"} and eleccion == "TES") or re.fullmatch(
                r"(?:el )?informe (?:de )?tesis", texto
            ):
                return Respuesta(
                    texto="¿Se refiere al informe de proyecto, al informe final o al de presustentación?",
                    via=Via.ACLARACION,
                    opciones=[
                        {"etiqueta": "Proyecto", "ficha": "TES_F03"},
                        {"etiqueta": "Informe final", "ficha": "TES_F05"},
                        {"etiqueta": "Presustentación", "ficha": "TES_F06"},
                    ],
                )
            if pendiente in {"informe", "el informe"} and eleccion == "TSP":
                return Respuesta(
                    texto="¿Se refiere al plan de trabajo o al informe final de suficiencia profesional?",
                    via=Via.ACLARACION,
                    opciones=[
                        {"etiqueta": "Plan de trabajo", "ficha": "TSP_F02"},
                        {"etiqueta": "Informe final", "ficha": "TSP_F05"},
                    ],
                )
            if (
                not conv.ficha_actual_id
                and not modalidad
                and re.fullmatch(r"a que correo (?:enviar )?(?:envio|mando) (?:los )?requisitos", texto)
            ):
                conv.entidades = {"consulta_titulo": analitica.enmascarar(texto)}
                return Respuesta(
                    texto="¿Para qué trámite necesita el correo?",
                    via=Via.ACLARACION,
                    opciones=[
                        *({"etiqueta": n, "mensaje": n} for n in titulacion.MODALIDADES.values()),
                        {
                            "etiqueta": "Convalidación de prácticas",
                            "ficha": "CPP_E01",
                            "intent": "CPP_envio_expediente",
                        },
                    ],
                )
            tramite = contexto.tramite_y_plazo(texto, conv.ficha_actual if conv.ficha_actual_id else None)
            if (
                not modalidad
                and not tramite
                and re.search(
                    r"design.*asesor|aproba.*(?:trabajo|informe)|design.*jurados|"
                    r"conformidad del asesor|declarar apto|repositorio|fecha y hora|"
                    r"dura mi asesor|emite la constancia de originalidad|subsanar el informe final|"
                    r"entregan el grado|tengo jurados|quienes son los tres jurados",
                    texto,
                )
                and not re.search(r"practica|traslado|convalid", texto)
            ):
                previa = conv.ficha_actual.codigo[:3] if conv.ficha_actual_id else None
                if previa in titulacion.MODALIDADES:
                    modalidad = previa
                else:
                    conv.entidades = {"consulta_titulo": analitica.enmascarar(texto)}
                    return Respuesta(
                        texto="¿Se refiere a tesis o a trabajo de suficiencia profesional?",
                        via=Via.ACLARACION,
                        opciones=[{"etiqueta": n, "mensaje": n} for n in titulacion.MODALIDADES.values()],
                    )
            if modalidad == "TSP" and "jurado" in texto and not re.search("fase|plan|informe final", texto):
                conv.entidades = {"jurados_tsp": {"campo": contexto.seccion(texto)}}
                return Respuesta(
                    texto="¿Son los jurados del plan (fase 2) o del informe final (fase 4)?",
                    via=Via.ACLARACION,
                    opciones=[
                        {"etiqueta": "Plan", "ficha": "TSP_F02"},
                        {"etiqueta": "Informe final", "ficha": "TSP_F04"},
                    ],
                )
            if modalidad == "TES" and not nlu.extraer_entidades(texto).get("fase"):
                if (
                    "conformidad del asesor" in texto
                    and contexto.seccion(texto) == "enviar_a"
                    and not re.search(r"proyecto|informe final", texto)
                ):
                    return Respuesta(
                        texto="¿Es el informe de conformidad del proyecto o del informe final?",
                        via=Via.ACLARACION,
                        opciones=[
                            {"etiqueta": "Proyecto", "ficha": "TES_F02", "intent": "TES_correo"},
                            {"etiqueta": "Informe final", "ficha": "TES_F04", "intent": "TES_correo"},
                        ],
                    )
                if "tengo jurados" in texto and "revisores del informe final" not in texto:
                    return Respuesta(
                        texto="¿Son los jurados revisores del informe final o los de la presustentación?",
                        via=Via.ACLARACION,
                        opciones=[
                            {"etiqueta": "Informe final", "ficha": "TES_F05", "intent": "TES_fase"},
                            {"etiqueta": "Presustentación", "ficha": "TES_F06", "intent": "TES_fase"},
                        ],
                    )
            seguimiento = contexto.seguimiento(conv, texto)
            if seguimiento:
                ficha, campo = seguimiento
                return self._responder_ficha(conv, ficha, None, 1.0, campo)
            aprendido = (
                Aprendizaje.objects.filter(
                    pregunta=texto,
                    estado="aprobada",
                    ficha__version_publicada__isnull=False,
                    ficha__proceso__activo=True,
                    ficha__reemplazada_por=None,
                )
                .select_related("ficha__version_publicada")
                .first()
            )
            if aprendido:
                return self._responder_ficha(conv, aprendido.ficha, None, 1.0, aprendido.seccion)
            if tramite:
                codigo, campo, nombre_intent, ambito = tramite
                if ficha := self._ficha_publicada(codigo):
                    intent = Intent.objects.filter(nombre=nombre_intent, activo=True).first()
                    respuesta = self._responder_ficha(conv, ficha, intent, 1.0, campo)
                    if ambito:
                        respuesta.texto = f"{ambito}, consulte esta información:\n\n{respuesta.texto}"
                    return respuesta
            if not conv.ficha_actual_id and re.fullmatch(
                r"(?:que (?:lleva|contiene) la ficha de evaluacion|que hace la comision de practicas preprofesionales)",
                texto,
            ):
                es_ficha = "ficha de evaluacion" in texto
                conv.entidades = {
                    "consulta_practicas": {
                        "regular": "PPP_T02" if es_ficha else "PPP_E04",
                        "convalidacion": "CPP_E01" if es_ficha else "CPP_E03",
                    }
                }
                return Respuesta(
                    texto="¿Se refiere a las prácticas regulares o a la convalidación por experiencia laboral?",
                    via=Via.ACLARACION,
                    opciones=[
                        {"etiqueta": "Prácticas regulares", "mensaje": "Prácticas regulares"},
                        {
                            "etiqueta": "Convalidación por experiencia laboral",
                            "mensaje": "Convalidación por experiencia laboral",
                        },
                    ],
                )
            destino_documentado = contexto.consulta_documentada(texto)
            if destino_documentado:
                codigo, campo, nombre_intent = destino_documentado
                if ficha := self._ficha_publicada(codigo):
                    intent = Intent.objects.filter(nombre=nombre_intent, activo=True).first()
                    return self._responder_ficha(conv, ficha, intent, 1.0, campo)
            if not conv.ficha_actual_id and (aclaracion := contexto.aclaracion_traslado(texto)):
                nombre_intent, pregunta = aclaracion
                return Respuesta(texto=pregunta, via=Via.ACLARACION, intent=nombre_intent)
            fase = nlu.extraer_entidades(texto).get("fase")
            if not conv.intent_pendiente and not re.search(
                r"\b(practicas?|traslado|convalidacion|bachillerato)\b", texto
            ):
                if modalidad is None and fase is not None and re.search(r"\b(?:fase|etapa|paso)\b", texto):
                    anterior = conv.ficha_actual.codigo[:3] if conv.ficha_actual_id else None
                    if anterior in titulacion.MODALIDADES:
                        modalidad = anterior
                    elif 1 <= fase <= 8 and not anterior:
                        conv.entidades = {"consulta_titulo": analitica.enmascarar(texto)}
                        return Respuesta(
                            texto="¿A qué modalidad de titulación corresponde la fase indicada?",
                            via=Via.ACLARACION,
                            opciones=[{"etiqueta": n, "mensaje": n} for n in titulacion.MODALIDADES.values()],
                        )
                    elif fase == 9:
                        modalidad = "TES"
                if modalidad and (destino := titulacion.destino(texto, modalidad)):
                    numero, nombre, campo = destino
                    ficha = self._ficha_publicada(f"{modalidad}_F{numero:02}")
                    if ficha:
                        intent = Intent.objects.filter(nombre=nombre, activo=True).first()
                        respuesta = self._responder_ficha(conv, ficha, intent, 1.0, campo)
                        if ficha.codigo == "TES_F05" and "tengo jurados" in texto:
                            respuesta.texto = (
                                "Si los jurados revisores ya aprobaron su informe, sigue la fase 5.\n\n"
                                + respuesta.texto
                            )
                        return respuesta
        if ficha_elegida:
            ficha = self._ficha_publicada(codigo=ficha_elegida)
            if ficha:
                # Si la ficha se eligió para completar un intent («¿a qué correo…?»), se
                # responde solo la sección que ese intent pide.
                intent = Intent.objects.filter(nombre=intent_elegido, activo=True).first() if intent_elegido else None
                return self._responder_ficha(conv, ficha, intent=intent, confianza=1.0)

        if intent_elegido and Intent.objects.filter(nombre=intent_elegido, activo=True).exists():
            texto_normalizado = nlu.normalizar_consulta(mensaje)
            prediccion = nlu.Prediccion(
                intent=intent_elegido,
                confianza=1.0,
                entidades=nlu.extraer_entidades(texto_normalizado),
                texto_normalizado=texto_normalizado,
            )
        else:
            prediccion = nlu.clasificar(mensaje)
            regla = contexto.precisar(prediccion)
            if conv.ficha_actual_id and prediccion.entidades.get("fase") is not None:
                if re.fullmatch(r"(?:y )?(?:en )?(?:la )?(?:fase |etapa |paso )?\d{1,2}", texto):
                    actual = conv.ficha_actual
                    codigo = actual.codigo[:-2] + str(prediccion.entidades["fase"]).zfill(2)
                    if not conv.intent_pendiente and (ficha := self._ficha_publicada(codigo)):
                        return self._responder_ficha(conv, ficha, None, 1.0)
            if regla and Intent.objects.filter(nombre=regla[0], activo=True).exists():
                prediccion.intent, prediccion.confianza = regla[0], 1.0
                prediccion.entidades.setdefault("fase", regla[1])

        # Respuesta a una aclaración pendiente: «la 3», «fase 2», «interno».
        if conv.intent_pendiente and prediccion.entidades and len(prediccion.texto_normalizado.split()) <= 3:
            prediccion.intent, prediccion.confianza = conv.intent_pendiente, 1.0
            prediccion.entidades = {**conv.entidades, **prediccion.entidades}

        traza = {
            "intent": prediccion.intent,
            "confianza": round(prediccion.confianza, 4),
            "alternativas": [(n, round(c, 4)) for n, c in prediccion.alternativas],
            "entidades": prediccion.entidades,
            "texto_normalizado": prediccion.texto_normalizado,
        }

        if prediccion.intent == INTENT_DERIVAR and prediccion.confianza >= self.umbrales.desambiguacion:
            respuesta = self._derivar(conv, motivo="solicitud_del_estudiante")
            respuesta.confianza = prediccion.confianza
        else:
            via = elegir_via(prediccion.confianza, conv.intentos_fallidos, self.umbrales)
            if via is Via.DERIVACION:
                respuesta = self._derivar(conv, motivo="intentos_fallidos")
            elif via is Via.DETERMINISTA:
                respuesta = self._determinista(conv, prediccion)
            elif via is Via.DESAMBIGUACION:
                respuesta = self._desambiguar(conv, prediccion)
            else:
                respuesta = self._rag(conv, mensaje, prediccion)

        respuesta.tokens_embedding += prediccion.tokens_embedding
        respuesta.traza = {**traza, **respuesta.traza, "via": respuesta.via.value}
        return respuesta

    # ------------------------------------------------------------------ vías
    def _determinista(self, conv, prediccion) -> Respuesta:
        intent = Intent.objects.select_related("proceso").get(nombre=prediccion.intent)
        conv.proceso_actual = intent.proceso
        fichas = list(
            intent.fichas.filter(version_publicada__isnull=False, reemplazada_por__isnull=True)
            .select_related("version_publicada")
            .order_by("fase", "codigo")
        )

        if not fichas:
            if intent.respuesta_fija:
                conv.intentos_fallidos = 0
                conv.intent_pendiente = ""
                return Respuesta(
                    texto=intent.respuesta_fija,
                    via=Via.DETERMINISTA,
                    intent=intent.nombre,
                    confianza=prediccion.confianza,
                    proceso_id=intent.proceso_id,
                    opciones=self._opciones_procesos() if intent.nombre == "GEN_saludo" else [],
                )
            # Intent sin ficha publicada: se intenta con la búsqueda restringida a su proceso.
            return self._rag(conv, prediccion.texto_normalizado, prediccion, procesos=[intent.proceso_id])

        if "fase" not in prediccion.entidades:
            fase = contexto.fase_implicita(intent.nombre, prediccion.texto_normalizado)
            if fase is not None:
                prediccion.entidades["fase"] = fase
        ficha = self._elegir_ficha(fichas, prediccion.entidades)
        if ficha is None:
            conv.intent_pendiente = intent.nombre
            conv.entidades = prediccion.entidades
            pregunta = intent.si_falta_entidad or "¿Sobre qué fase o etapa del trámite desea información?"
            return Respuesta(
                texto=pregunta,
                via=Via.ACLARACION,
                intent=intent.nombre,
                confianza=prediccion.confianza,
                proceso_id=intent.proceso_id,
                opciones=[
                    {"etiqueta": f.version_publicada.contenido["titulo"], "ficha": f.codigo, "intent": intent.nombre}
                    for f in fichas
                ],
            )
        return self._responder_ficha(conv, ficha, intent=intent, confianza=prediccion.confianza)

    def _responder_ficha(
        self, conv, ficha: Ficha, intent: Intent | None, confianza: float, campo=None, *, texto_breve=None
    ) -> Respuesta:
        contenido = ficha.version_publicada.contenido
        conv.ficha_actual = ficha
        conv.proceso_actual_id = ficha.proceso_id
        conv.intent_pendiente = ""
        conv.entidades = {}
        conv.intentos_fallidos = 0
        secciones = (
            list(campo) if isinstance(campo, tuple) else [campo] if campo else intent.secciones if intent else None
        )
        texto = texto_breve or respuestas.componer(contenido, secciones, ficha.proceso_id)
        opciones = [{"etiqueta": "Ver detalles del trámite", "ficha": ficha.codigo}] if texto_breve or secciones else []
        siguiente = (contenido.get("siguiente_fase") or "").strip()
        if m := RE_CODIGO.search(siguiente):
            siguiente = m[0]
            titulo = respuestas.titulo_de_codigo(siguiente, ficha.proceso_id)
            if titulo:
                opciones.append({"etiqueta": f"Siguiente: {titulo}", "ficha": siguiente})
        return Respuesta(
            texto=texto,
            via=Via.DETERMINISTA,
            intent=intent.nombre if intent else "",
            confianza=confianza,
            fichas=[{"codigo": ficha.codigo, "titulo": contenido["titulo"], "proceso": contenido.get("proceso")}],
            opciones=opciones,
            proceso_id=ficha.proceso_id,
        )

    def _desambiguar(self, conv, prediccion) -> Respuesta:
        nombres = [n for n, _ in prediccion.alternativas[:2]]
        intents = {i.nombre: i for i in Intent.objects.filter(nombre__in=nombres)}
        opciones = [{"etiqueta": (intents[n].descripcion or n)[:90], "intent": n} for n in nombres if n in intents]
        return Respuesta(
            texto=respuestas.PREGUNTA_DESAMBIGUACION,
            via=Via.DESAMBIGUACION,
            intent=prediccion.intent or "",
            confianza=prediccion.confianza,
            opciones=opciones,
        )

    def _rag(
        self, conv, mensaje, prediccion, procesos: list[int] | None = None, aspecto: re.Pattern | None = None
    ) -> Respuesta:
        if procesos is None and prediccion.intent and prediccion.confianza >= 0.25:
            proceso_id = Intent.objects.filter(nombre=prediccion.intent).values_list("proceso_id", flat=True).first()
            procesos = [proceso_id] if proceso_id else None

        pregunta = prediccion.texto_normalizado
        relevantes = self._buscar_respaldo(pregunta, prediccion, procesos, aspecto)
        if not relevantes and procesos and aspecto is None:
            relevantes = self._buscar_respaldo(pregunta, prediccion, None, aspecto)

        if not relevantes:
            return self._fallo(conv, prediccion, motivo="sin_secciones_relevantes")

        fragmentos = [
            generacion.FragmentoContexto(
                codigo=r.seccion.ficha.codigo,
                titulo=r.seccion.version.contenido["titulo"],
                seccion=r.seccion.seccion.replace("_", " ").capitalize(),
                # La primera línea del texto indexado repite título y sección.
                texto=r.seccion.texto.split("\n", 1)[-1],
                pendiente=r.seccion.version.contenido.get("estado_dato") == Ficha.EstadoDato.PENDIENTE,
            )
            for r in relevantes
        ]

        disponible, motivo = generacion.llm_disponible()
        try:
            resultado = generacion.redactar(mensaje, fragmentos) if disponible else None
        except ErrorProveedor:
            resultado, motivo = None, "error_proveedor_llm"
        if resultado is None:
            # Sin LLM la respuesta se arma copiando las secciones: sigue sin inventar nada.
            usuario = generacion.armar_mensaje_usuario(mensaje, fragmentos)
            resultado = ResultadoLLM(LLMExtractivo().generar(generacion.SISTEMA, usuario, 600).texto)

        por_codigo = {r.seccion.ficha.codigo: r.seccion for r in relevantes}
        citados = [c for c in dict.fromkeys(RE_CODIGO.findall(resultado.texto)) if c in por_codigo]
        usados = citados or list(por_codigo)
        fuentes = [r.seccion.texto for r in relevantes if r.seccion.ficha.codigo in usados]
        verificacion = validacion.validar(resultado.texto, fuentes)

        if not verificacion.valida:
            derivacion = self._derivar(conv, motivo="validacion_fallida")
            derivacion.texto = f"{respuestas.SIN_RESPALDO} {derivacion.texto}"
            derivacion.validacion_fallida = True
            derivacion.no_respaldados = verificacion.no_respaldados
            derivacion.tokens_entrada, derivacion.tokens_salida = resultado.tokens_entrada, resultado.tokens_salida
            return derivacion

        conv.intentos_fallidos = 0
        conv.intent_pendiente = ""
        primera = por_codigo[usados[0]]
        if len(usados) == 1:
            conv.ficha_actual_id = primera.ficha_id
            conv.proceso_actual_id = primera.proceso_id
        else:
            conv.ficha_actual = None
        return Respuesta(
            texto=resultado.texto,
            via=Via.RAG,
            intent=prediccion.intent or "",
            confianza=prediccion.confianza,
            fichas=[
                {
                    "codigo": c,
                    "titulo": por_codigo[c].version.contenido["titulo"],
                    "proceso": por_codigo[c].version.contenido.get("proceso"),
                }
                for c in usados
            ],
            motivo=motivo,
            proceso_id=primera.proceso_id,
            tokens_entrada=resultado.tokens_entrada,
            tokens_salida=resultado.tokens_salida,
            traza={"secciones": [(r.seccion.ficha.codigo, r.seccion.seccion, round(r.puntaje, 4)) for r in relevantes]},
        )

    @staticmethod
    def _buscar_respaldo(pregunta, prediccion, procesos, aspecto):
        resultados = recuperacion.buscar(pregunta, prediccion.vector, prediccion.proveedor_vector, procesos, k=12)
        return [
            r
            for r in resultados
            if recuperacion.es_relevante(r)
            and respaldos.respalda(
                pregunta,
                r.seccion.version.contenido["titulo"],
                nlu.normalizar_consulta(r.seccion.texto.partition("\n")[2]),
                aspecto,
            )
        ][:6]

    def _fallo(self, conv, prediccion, motivo: str) -> Respuesta:
        conv.intentos_fallidos += 1
        if conv.intentos_fallidos >= self.umbrales.intentos_antes_de_derivar:
            respuesta = self._derivar(conv, motivo=motivo)
            respuesta.texto = f"{respuestas.SIN_RESPALDO} {respuesta.texto}"
            return respuesta
        return Respuesta(
            texto=respuestas.NO_ENTENDIDO,
            via=Via.RAG,
            intent=prediccion.intent or "",
            confianza=prediccion.confianza,
            motivo=motivo,
            opciones=self._opciones_procesos(),
        )

    def _derivar(self, conv, motivo: str) -> Respuesta:
        conv.intentos_fallidos = 0
        conv.intent_pendiente = ""
        return Respuesta(
            texto=self.cfg.contacto_derivacion,
            via=Via.DERIVACION,
            intent=INTENT_DERIVAR,
            derivada=True,
            motivo=motivo,
            proceso_id=conv.proceso_actual_id,
        )

    # ------------------------------------------------------------- auxiliares
    @staticmethod
    def _elegir_ficha(fichas: list[Ficha], entidades: dict) -> Ficha | None:
        tipo = entidades.get("tipo_traslado")
        if tipo:
            marca = "TRA_I" if tipo == "interno" else "TRA_X"
            fichas = [f for f in fichas if f.codigo.startswith(marca)] or fichas
        if len(fichas) == 1:
            return fichas[0]
        fase = entidades.get("fase")
        if fase is not None:
            coincidentes = [f for f in fichas if f.fase == fase]
            if len(coincidentes) == 1:
                return coincidentes[0]
        return None

    @staticmethod
    def _ficha_publicada(codigo: str) -> Ficha | None:
        return (
            Ficha.objects.filter(
                codigo=codigo, proceso__activo=True, version_publicada__isnull=False, reemplazada_por__isnull=True
            )
            .select_related("version_publicada")
            .first()
        )

    @staticmethod
    def _opciones_procesos() -> list[dict]:
        from apps.conocimiento.models import Proceso

        procesos = Proceso.objects.filter(activo=True, visible_en_portal=True).exclude(clave="general")
        return [{"etiqueta": p.nombre, "mensaje": f"Información sobre {p.nombre}"} for p in procesos[:6]]
