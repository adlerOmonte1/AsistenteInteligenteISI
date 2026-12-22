"""Resolución de referencias de fase y preguntas breves de seguimiento."""

import re
from datetime import timedelta

from django.utils import timezone

from apps.conocimiento.models import Edicion
from apps.nlu.services import extraer_entidades

SERIES = {
    "TES": "tesis",
    "TSP": "suficiencia",
    "PPP": "practicas-2021",
    "BAC": "bachiller",
    "CPP": "convalidacion-ppp",
    "TRA": "traslados",
}


def enriquecer(fuentes):
    if not fuentes:
        return
    pares = {(f.get("proceso"), SERIES.get(f["codigo"][:3])) for f in fuentes}
    ediciones = (
        Edicion.objects.filter(
            estado="publicada",
            proceso__clave__in=[p for p, _ in pares],
            proceso__activo=True,
            proceso__visible_en_portal=True,
        )
        .order_by("numero")
        .values_list("proceso__clave", "serie", "pk", "titulo", "numero")
    )
    mapa = {(p, s): (pk, t, n) for p, s, pk, t, n in ediciones}
    for f in fuentes:
        if f.get("documento"):
            continue
        key = (f.get("proceso"), SERIES.get(f["codigo"][:3]))
        if key in mapa:
            pk, t, n = mapa[key]
            f.update(documento=pk, referencia=f"{t} · v{n}")


def historial(texto, conv):
    candidatos = [
        ("suficiencia", "suficiencia"),
        ("tesis", "tesis"),
        ("traslado", "traslados"),
        ("bachiller", "bachiller"),
        ("practica", "convalidacion-ppp" if "convalid" in texto else "practicas-2021"),
    ]
    serie = next((s for palabra, s in candidatos if palabra in texto), None)
    if not serie and conv.ficha_actual_id:
        serie = SERIES.get(conv.ficha_actual.codigo[:3])
    ed = (
        Edicion.objects.filter(serie=serie, estado="publicada", proceso__activo=True, proceso__visible_en_portal=True)
        .select_related("proceso")
        .defer("archivo", "texto")
        .order_by("-numero")
        .first()
    )
    if not ed:
        return None
    resumen = [f"**{ed.titulo} · versión {ed.numero}**", ed.motivo]
    if ed.numero == 1:
        resumen.append(
            {
                "tesis": (
                    "La guía anterior mencionaba dos revisiones. El PDF recibido no fija ese límite y "
                    "señala 30 días para subsanar en la fase 4. Confirme el cómputo de los seis meses con "
                    "Coordinación."
                ),
                "suficiencia": (
                    "El documento precisa que los dos años se cuentan después del grado de bachiller y que "
                    "el plazo de evaluación del plan es de 15 días hábiles."
                ),
                "traslados": (
                    "La guía anterior pedía copia autenticada para ambos trámites. La nueva exige el "
                    "original para traslado externo y copia autenticada para interno."
                ),
            }.get(serie, "Es la primera versión registrada. No hay otra edición para comparar.")
        )
    for cambio in ed.cambios[:4]:
        resumen.append(
            f"**{cambio['codigo']} · {cambio['campo']}**\nAntes: {cambio['antes']}\nAhora: {cambio['despues']}"
        )
    resumen.append("Puede revisar el historial completo en Documentos y normativa.")
    return "\n\n".join(resumen), dict(
        codigo=ed.serie,
        titulo=ed.titulo,
        proceso=ed.proceso.clave,
        documento=ed.pk,
        referencia=f"{ed.titulo} · v{ed.numero}",
    )


def seccion(texto):
    for patron, campo in [
        (r"\b(gratis|gratuit[oa]|tarifa)\b", "pago"),
        (r"\b(mismo dia|cuanto dura|cuanto se demora)\b", "plazo"),
        (r"\b(a que oficina|donde dejo|donde entrego|quien emite la constancia)\b", "enviar_a"),
        (r"\b(que comparan|que se hace|donde veo|como registro|quien manda la resolucion)\b", "pasos"),
        (r"\b(cuanto cuesta|cuanto sale|cuanto pago|pago|precio|costo|cuesta|monto|vale|tasa)\b", "pago"),
        (r"\b(correo|email|a donde envio|donde mando|donde envio)\b", "enviar_a"),
        (r"\b(plazo|demora|tarda|cuanto tiempo|cuantos dias|hasta cuando|duracion)\b", "plazo"),
        (r"\b(requisitos?|documentos|papeles|que necesito|que presento|que piden|que llevo)\b", "requisitos"),
        (r"\b(pasos|procedimiento|como tramito)\b", "pasos"),
    ]:
        if re.search(patron, texto):
            return campo
    return None


def resumen_documentado(texto):
    if re.fullmatch(r"tesis o (?:trabajo de )?suficiencia profesional", texto):
        return ("TES_F00", "TSP_F00"), "requisitos", "TES_modalidad"
    if re.fullmatch(r"cuanto dura (?:mi|el) asesor(?: tecnico)?", texto):
        return ("TES_F01", "TSP_F01"), "plazo", "TES_plazo"
    if re.fullmatch(r"quien emite la constancia de originalidad", texto):
        return ("TES_F03", "TSP_F03"), "requisitos", "TES_requisitos"
    if (
        re.search(r"\bintern[oa]\b", texto)
        and re.search(r"\bextern[oa]\b", texto)
        and re.search(r"\blogin\b|\bregistr\w*\b", texto)
    ):
        return ("TRA_I05", "TRA_X05"), "pasos", "TRA_diferencia"
    if re.search(r"\bpracticas\b", texto) and not re.search("convalid|experiencia", texto):
        if "todo el proceso" in texto and seccion(texto) == "pago":
            return ("PPP_E01", "PPP_E02", "PPP_E04"), "pago", "PPP_costo"
        if re.search(r"^plazos? de (?:las )?practicas", texto):
            return ("PPP_E01", "PPP_E02", "PPP_E04"), "plazo", "PPP_plazo"
    return None


def tramite_y_plazo(texto, ficha_actual=None):
    """Resuelve consultas concretas con una sola ficha y delimita los casos ambiguos."""
    previa = ficha_actual.codigo[:3] if ficha_actual else None
    if not re.search(r"\b(?:suficiencia|bachiller|practicas|traslado|convalid\w*)\b", texto) and (
        previa in (None, "TES") or "tesis" in texto
    ):
        ambito_tesis = None if "tesis" in texto or previa == "TES" else "Si se refiere a la titulación por tesis"
        if re.search(r"\bquienes (?:son|integran) (?:los )?tres jurados\b", texto):
            return "TES_F06", "requisitos", "TES_requisitos", ambito_tesis
        if "boleta de pago" in texto and extraer_entidades(texto).get("fase") == 7:
            return "TES_F07", "pago", "TES_costo", ambito_tesis
        if "repositorio" in texto and re.search(r"\b(?:constancia|envio|mando|presento|documentos)\b", texto):
            return "TES_F09", "requisitos", "TES_requisitos", ambito_tesis
        if re.search(r"\bantes de (?:la )?(?:fase|etapa) 1\b", texto) and seccion(texto) == "requisitos":
            return "TES_F00", "requisitos", "TES_ruta_academica", ambito_tesis
    if (
        seccion(texto) == "enviar_a"
        and re.search(r"\b(?:etapa|fase|paso) 3\b", texto)
        and re.search(r"\b(?:documentos|fichas)\b", texto)
        and not re.search(r"\b(?:tesis|suficiencia|convalid\w*|traslado|bachiller)\b", texto)
        and (previa in (None, "PPP") or "practicas" in texto)
    ):
        ambito = None if previa == "PPP" or "practicas" in texto else "Si se refiere a la ejecución de las prácticas"
        return "PPP_E03", "enviar_a", "PPP_correo_etapa", ambito
    if (
        re.search(r"\b(?:tramite|opcion)\b", texto)
        and re.search(r"\b(?:login|sistema|plataforma)\b", texto)
        and re.search(r"\basesor(?: tecnico)?\b", texto)
        and not re.search(r"suficiencia|metodologic|practicas|traslado|convalid", texto)
        and (previa != "TSP" or "tesis" in texto)
    ):
        ambito = None if "tesis" in texto or previa == "TES" else "Si se refiere al asesor técnico de tesis"
        return "TES_F01", "pasos", "TES_fase", ambito

    traslado = re.search(r"\b(?:traslados?|cursos?|asignaturas?|intern[oa]|extern[oa])\b", texto)
    if traslado:
        return None
    convalidacion = re.search(r"\bconvalid\w*\b|experiencia laboral", texto)
    if (
        previa in (None, "CPP")
        and re.search(r"\btrabaj\w*\b", texto)
        and re.search(r"\b(?:de mi carrera|de mi especialidad|vinculad[oa] a (?:mi|la) especialidad)\b", texto)
        and re.search(r"\b(?:debe|tiene que|necesito)\b", texto)
        and not re.search(r"\b(?:tesis|suficiencia)\b", texto)
    ):
        ambito = None if previa == "CPP" or convalidacion else "Si se refiere a convalidar prácticas por experiencia"
        return "CPP_E00", "requisitos", "CPP_condiciones", ambito
    if previa != "TRA" and convalidacion and re.search(r"\bciclos?\b", texto):
        ambito = None if previa == "CPP" or "practicas" in texto else "Si se refiere a convalidar prácticas"
        return "CPP_E00", "requisitos", "CPP_condiciones", ambito
    if previa == "CPP" or (convalidacion and re.search(r"\bpracticas\b|experiencia laboral", texto)):
        if "ficha de evaluacion" in texto and re.search(r"\b(?:lleva|contiene|incluye|requisitos)\b", texto):
            return "CPP_E01", "requisitos", "CPP_requisitos_expediente", None
        if "comision" in texto and re.search(r"\b(?:que hace|funcion|que evalua)\b", texto):
            return "CPP_E03", "pasos", "CPP_etapa_info", None
    if (
        "convalidacion" in texto
        and re.search(r"\b(?:inicio|iniciar|empiezo|empezar|comienzo|comenzar)\b", texto)
        and re.search(r"\b(?:donde|como|sistema|plataforma)\b", texto)
        and previa != "TRA"
    ):
        ambito = (
            None
            if re.search(r"practicas|experiencia laboral", texto)
            else ("Si se refiere a la convalidación de prácticas por experiencia laboral")
        )
        return "CPP_E01", "pasos", "CPP_envio_expediente", ambito

    if seccion(texto) == "plazo" and re.search(r"\binforme\b", texto):
        es_practicas = re.search(r"\bpracticas\b", texto)
        if convalidacion or (previa == "CPP" and "informe final" not in texto):
            return "CPP_E01", "plazo", "CPP_plazo", None
        if es_practicas and ("informe final" in texto or previa == "PPP"):
            return "PPP_E04", "plazo", "PPP_plazo", None
        if es_practicas and not re.search(r"\b(?:tesis|suficiencia)\b", texto):
            return "CPP_E01", "plazo", "CPP_plazo", "Si se refiere al informe de convalidación por experiencia laboral"
    return None


def aclaracion_traslado(texto):
    tipo = extraer_entidades(texto).get("tipo_traslado")
    if not tipo:
        return None
    if tipo == "externo" and re.search(r"\b(?:cinco|5(?:[.,]00)?) soles\b", texto):
        if not re.search(r"\b(?:certificado|solicitud|silabos?)\b", texto):
            return "TRA_costo", "¿Se refiere al derecho de trámite del certificado o al pago de la solicitud externa?"
    if not re.search(r"\btraslados?\b", texto):
        return None
    if tipo == "externo" and re.search(r"\b(?:paso a paso|guia\w*|proceso completo)\b", texto):
        if not re.search(r"\b(?:hacia|desde|vengo|destino|origen)\b", texto):
            return (
                "TRA_pasos",
                "¿Se traslada desde la UDH hacia otra universidad o desde otra institución hacia la UDH? "
                "El sentido del procedimiento documentado requiere confirmación con Coordinación.",
            )
    if seccion(texto) == "plazo" or re.search(r"\bcuanto demora\b", texto):
        if not re.search(
            r"\b(?:certificado|constancia|silabos?|evaluacion|resolucion|registr\w*|etapa|fase|solicitud|documentos?)\b",
            texto,
        ):
            return "TRA_plazo", "¿Por qué etapa o documento del traslado desea conocer el plazo?"
    return None


def consulta_documentada(texto):
    """Devuelve la sección publicada cuando el trámite y la etapa están identificados."""
    if re.fullmatch(r"que (?:es|contiene) el anexo 0?9", texto):
        return "PPP_T02", "pasos", "PPP_anexo_info"
    if (
        "suficiencia profesional" in texto
        and re.search(r"\b(evidencias?|experiencia)\b", texto)
        and re.search(r"organiz\w*|carpetas?|subcarpetas?|comprim\w*", texto)
    ):
        return "TSP_F00", "pasos", "TSP_experiencia_previa"
    if re.fullmatch(r"donde queda la facultad(?: de ingenieria)?", texto):
        return "TES_F00", "enviar_a", "TES_correo"
    if "bachiller" in texto:
        if seccion(texto) == "pago" and not re.search(
            r"\b(?:tesis|suficiencia|practicas?|traslado|convalid\w*|fotos?|fotograf\w*|dni|diploma|duplicado|certificado|fase|paso|etapa)\b",
            texto,
        ):
            return "BAC_P01", "pago", "BAC_costo"
        if "consejo de facultad" in texto and re.search(r"despues|sigue", texto):
            return "BAC_P06", "pasos", "BAC_plazos_consejo"
        if ("oficina" in texto or "requisito" in texto) and re.search("atendi|verific|donde veo", texto):
            return "BAC_P04", "pasos", "BAC_seguimiento"
        if re.search(r"(paso|fase|etapa) 5\b", texto) and seccion(texto) == "pasos":
            return "BAC_P05", "pasos", "BAC_requisitos_paso"
    if (
        "solicitud" in texto
        and "convalid" in texto
        and re.search("dirij|dirig", texto)
        and not re.search("traslado|curso", texto)
    ):
        if re.search("practica|experiencia|laboral", texto):
            return "CPP_E01", "requisitos", "CPP_requisitos_expediente"
    if "objetante" in texto and seccion(texto) == "pago":
        return "TES_F02", "pago", "TES_costo"
    if "objetante" in texto and re.search(r"\bque es\b|\bque hace\b", texto):
        return "TES_F02", "pasos", "TES_fase"
    if re.search(r"\bya aprobe (?:mis |las )?practicas\b", texto):
        return "PPP_E04", "siguiente_fase", "PPP_siguiente_paso"
    if re.search(r"\bpracticas\b", texto):
        if re.search(r"faltas|inasistencias", texto):
            return "PPP_T01", "requisitos", "PPP_anulacion"
        if re.search(r"puedo hacer.*empresa|trabaj\w*.*(?:anos|años|meses).*hacer", texto):
            return "PPP_E00", None, "PPP_requisitos_inicio"
    if re.search(r"\bplan de (?:practicas|ppp)\b", texto) and (
        seccion(texto) == "pago" or re.search(r"\bcuanto se paga\b", texto)
    ):
        return "PPP_E02", "pago", "PPP_costo"
    if re.search(r"cada cuanto.*(?:reun|reunion).*supervisor", texto):
        return "PPP_E03", "plazo", "PPP_asesor_supervisor"
    tipo = extraer_entidades(texto).get("tipo_traslado")
    campo = seccion(texto)
    if tipo == "interno" and "evaluacion" in texto and re.search(r"sigue|despues", texto):
        return "TRA_I07", "pasos", "TRA_siguiente_fase"
    if tipo == "externo" and "universidad de destino" in texto and re.search(r"reconoc|convalid", texto):
        return "TRA_X07", "pasos", "TRA_destino"
    if tipo == "interno" and "solicitud" in texto and re.search("como va|estado|seguimiento", texto):
        return "TRA_I05", "pasos", "TRA_estado"
    if (
        tipo == "externo"
        and "solicitud" in texto
        and re.search(r"observad[ao]|que falta|como va|estado|seguimiento", texto)
    ):
        return "TRA_X05", "pasos", "TRA_estado"
    if tipo == "externo" and re.search(r"\bregistr\w*\b", texto):
        return "TRA_X05", "pasos", "TRA_registro"
    if tipo == "externo" and campo == "plazo" and "evaluacion" in texto and "constancia" not in texto:
        return "TRA_X06", "plazo", "TRA_plazo"
    if tipo == "externo" and re.search("universidad.*resolucion|resolucion.*universidad", texto) and "sigue" in texto:
        return "TRA_X07", "pasos", "TRA_siguiente_fase"
    if tipo and campo:
        prefijo = "TRA_I" if tipo == "interno" else "TRA_X"
        if campo == "pago" and re.search(r"\bcertificado(?: de estudios)?\b", texto):
            return prefijo + "01", "pago", "TRA_costo"
        if "constancia" in texto:
            intent = {"pago": "TRA_costo", "plazo": "TRA_plazo"}.get(campo, "TRA_constancia")
            return prefijo + "02", campo, intent
        if "silabo" in texto and campo == "pago":
            return prefijo + "03", campo, "TRA_costo"
        if campo == "enviar_a" and re.search("documentos|requisitos", texto):
            return prefijo + "04", campo, "TRA_presentacion"
        if "resolucion" in texto and "quien manda" in texto and tipo == "externo":
            return "TRA_X06", "pasos", "TRA_resolucion"
        if "comparan" in texto and tipo == "interno":
            return "TRA_I06", "pasos", "TRA_evaluacion"
    return None


def seguimiento(conv, texto):
    if not conv.ficha_actual_id or conv.intent_pendiente or timezone.now() - conv.actualizada > timedelta(minutes=30):
        return None
    f = conv.ficha_actual
    if not f.version_publicada_id or f.reemplazada_por_id or not f.proceso.activo:
        return None
    if re.fullmatch(
        r"(?:quiero |dame |muestrame |explicame )?(?:ver )?(?:mas detalles|mas informacion|el proceso completo)",
        texto,
    ):
        return f, None
    if re.fullmatch(r"(?:y )?(?:que sigue|siguiente(?: paso| fase)?|despues|ahora que|que viene despues)", texto):
        m = re.search(r"\b[A-Z]{3}_[A-Z]\d\d\b", f.version_publicada.contenido["siguiente_fase"])
        if m:
            destino = f.proceso.fichas.filter(
                codigo=m[0], version_publicada__isnull=False, reemplazada_por=None
            ).first()
            if destino:
                return destino, None
        return f, "siguiente_fase"
    campo = seccion(texto)
    if campo and re.fullmatch(
        r"(?:y |el |la |los |las |que |cual |es |son |tiene |hay |se |de |para |cuanto |cuantos |"
        r"cuesta |pago |costo |precio |correo |enviar |envio |mando |a |donde |dias |plazo |"
        r"demora |tarda |tiempo |requisitos |necesito |documentos |papeles |piden |eso |esto |pasos )+",
        texto + " ",
    ):
        return f, campo
    return None


def pregunta_horas_ppp(texto, ficha_actual):
    """Una pregunta por la cantidad de horas, sin confundirla con pasos posteriores."""
    pregunta = re.search(r"\b(?:cuantas horas|(?:cual es el )?(?:total|numero|cantidad) de horas)\b", texto)
    practicas = re.search(r"\bpracticas\b", texto) or (ficha_actual and ficha_actual.codigo.startswith("PPP_"))
    return (
        pregunta
        and practicas
        and not re.search(
            r"\b(?:convalid\w*|por dia|por semana|diarias?|semanales?|al dia|a la semana|me faltan|tarda|demora)\b",
            texto,
        )
    )


def precisar(p):
    texto = p.texto_normalizado
    tipo = p.entidades.get("tipo_traslado")
    if tipo:
        if re.search(
            r"\b(traslado|convalidacion|certificado|silabos|constancia|requisitos|papeles|documentos)\b", texto
        ):
            campo = seccion(texto)
            if re.search(r"original|copia|autenticad", texto):
                return "TRA_certificado", 4
            if re.search("silabo", texto):
                fase = 3
            elif "constancia" in texto:
                fase = 2
            elif "certificado" in texto:
                fase = 1
            elif "registr" in texto or "login" in texto:
                fase = 5
            elif "resolucion" in texto:
                fase = 7 if tipo == "interno" else 6
            elif "evaluacion" in texto or "comparan" in texto:
                fase = 6
            elif campo == "requisitos":
                fase = 4
            else:
                return None
            nombre = {"pago": "costo", "plazo": "plazo"}.get(campo) or {
                1: "certificado",
                2: "constancia",
                3: "silabos",
                4: "requisitos",
                5: "registro",
                6: "resolucion" if "resolucion" in texto else "evaluacion",
                7: "resolucion",
            }[fase]
            return "TRA_" + nombre, fase
    if "convalid" in texto and ("practica" in texto or "experiencia laboral" in texto):
        campo = seccion(texto)
        if "resolucion" in texto:
            return "CPP_resultado", 4
        if "sustentar" in texto or "sustentacion" in texto:
            return "CPP_sustentacion", 3
        if campo == "pago":
            return "CPP_costo", 1
        if "correo" in texto or "envio" in texto:
            return "CPP_envio_expediente", 1
        if re.search(r"meses|ciclo|experiencia|tiempo de trabajo", texto):
            return "CPP_condiciones", 0
        if campo == "plazo":
            return "CPP_plazo", 1
        if campo == "requisitos" or "anexo" in texto:
            return "CPP_requisitos_expediente", 1
    return None


def fase_implicita(intent, texto):
    if intent.startswith("TES_"):
        for patron, fase in [
            ("fecha y hora|ya declare apto", 8),
            ("declarar apto|declaracion de aptitud", 7),
            ("pre ?sustenta", 6),
            ("repositorio|consejo de facultad|optar el titulo", 9),
            ("aproba.*informe final", 5),
            ("jurados revisores|revisiones|subsanar.*informe final", 4),
            ("aproba.*proyecto|aproba.*trabajo de investigacion", 3),
            ("objetante", 2),
            ("design.*asesor|tesis en pareja|dura mi asesor|curso de conducta", 1),
        ]:
            if re.search(patron, texto):
                return fase
    if intent.startswith("TSP_") and "fecha y hora" in texto:
        return 7
    if intent == "CPP_etapa_info":
        if "comision" in texto:
            return 3
        if "programa academico" in texto:
            return 2
    if intent.startswith("PPP_"):
        for patron, fase in [
            ("informe final|sustentacion|termine.*horas|terminar.*informe", 4),
            ("durante.*practica|ejecucion", 3),
            (r"\bplan\b", 2),
            (r"anexos? 0?[23]\b", 1),
            ("carta de presentacion|carta de aceptacion", 1),
        ]:
            if re.search(patron, texto):
                return fase
        if "practica" in texto and intent in ("PPP_diagnostico_etapa", "PPP_requisitos_etapa"):
            return 0
    return extraer_entidades(texto).get("fase")
