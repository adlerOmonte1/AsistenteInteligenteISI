import re
from difflib import SequenceMatcher
from hashlib import sha256
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from ..models import TITULOS_SECCION, Edicion, Proceso
from .contrato import errores_de_ficha
from .lectura import leer
from .publicacion import publicar

INICIALES = [
    ("titulo_tesis", "tesis", "Sustentación de tesis", "titulacion/2026-12-16/tesis.pdf"),
    ("titulo_tsp", "suficiencia", "Trabajo de suficiencia profesional", "titulacion/2026-12-16/suficiencia.docx"),
    ("ppp", "practicas-2021", "Prácticas preprofesionales · Plan 2021", "tramites/2026-12-16/practicas-2021.docx"),
    (
        "bachiller_conv_ppp",
        "convalidacion-ppp",
        "Convalidación de prácticas preprofesionales",
        "tramites/2026-12-16/convalidacion-ppp.docx",
    ),
    ("bachiller_conv_ppp", "bachiller", "Trámite virtual de bachiller", "tramites/2026-12-16/bachiller.jpg"),
    ("traslados", "traslados", "Convalidación por traslado interno y externo", "tramites/2026-12-16/traslados.docx"),
]


def inicializar():
    for clave, serie, titulo, ruta in INICIALES:
        proceso = Proceso.objects.filter(clave=clave).first()
        archivo = settings.REPO_DIR / "docs" / "01-levantamiento" / ruta
        if not proceso or not archivo.exists() or Edicion.objects.filter(proceso=proceso, serie=serie).exists():
            continue
        datos = archivo.read_bytes()
        texto = (
            archivo.with_suffix(".md").read_text(encoding="utf8")
            if archivo.suffix == ".jpg"
            else leer(archivo.name, datos)
        )
        Edicion.objects.create(
            proceso=proceso,
            serie=serie,
            titulo=titulo,
            nombre=archivo.name,
            archivo=datos,
            huella=sha256(datos).hexdigest(),
            texto=texto,
            estado="publicada",
            numero=1,
            publicada=timezone.now(),
            motivo="Documento inicial del 16/12/2026",
        )


def comparar(anterior, actual):
    a, b = anterior.splitlines(), actual.splitlines()
    return [
        {"antes": "\n".join(a[i:j]), "despues": "\n".join(b[k:fin])}
        for t, i, j, k, fin in SequenceMatcher(None, a, b).get_opcodes()
        if t != "equal"
    ]


def fichas(proceso):
    return proceso.fichas.filter(version_publicada__isnull=False, reemplazada_por=None).select_related(
        "version_publicada"
    )


def identificar(texto, registros):
    from django.utils.text import slugify

    def firmas(cadena):
        palabras = slugify(cadena.replace("\n", " ")).split("-")
        return set(zip(palabras, palabras[1:], strict=False))

    consulta = firmas(texto)
    mejor, puntaje = None, 0.12
    vistos = set()
    for registro in registros.filter(estado="publicada").order_by("-numero").only("serie", "proceso_id", "texto"):
        serie = (registro.proceso_id, registro.serie)
        if serie in vistos:
            continue
        vistos.add(serie)
        referencia = firmas(registro.texto)
        comunes = len(consulta & referencia)
        valor = 2 * comunes / max(1, len(consulta) + len(referencia))
        if comunes >= 4 and valor > puntaje:
            mejor, puntaje = registro.id, valor
    return mejor


def propuestas(ed):
    """Usa bloques etiquetados y sustituciones literales de líneas sin ambigüedad."""
    cambios = []
    bloques = re.split(r"(?im)^\s*#*\s*([A-Z]{3}_[A-Z]\d\d)\b[^\n]*", ed.texto)
    por_codigo = dict(zip(bloques[1::2], bloques[2::2], strict=True))
    fases = re.split(r"(?im)^[ \t]*FASE[ \t]+(?:N[º°.]?\s*)?(\d+)\b[^\n]*", ed.texto)
    por_fase = dict(zip(fases[1::2], fases[2::2], strict=True))
    candidatas = list(fichas(ed.proceso))
    for f in candidatas:
        actual = f.version_publicada.contenido
        bloque = por_codigo.get(f.codigo, "")
        if not bloque and sum(o.fase == f.fase for o in candidatas) == 1:
            fase = por_fase.get(str(f.fase), "")
            # Solo proponer campos explícitos de la fase, nunca inferir importes.
            for linea in fase.splitlines():
                pago = re.fullmatch(r"(?i)[•*-]?\s*PAGO\s*:?\s*(S/\s*[\d.,]+)", linea)
                if pago:
                    bloque += "\nPago: " + pago[1]
                if re.match(r"(?i)^(Plazo|Enviar a|Pago):\s*\S", linea):
                    bloque += "\n" + linea
        campos = {}
        secciones = "|".join(map(re.escape, TITULOS_SECCION.values()))
        for parte in re.finditer(
            rf"(?im)^#*\s*({secciones})[ \t]*(?::[ \t]*|\n)([\s\S]*?)(?=^#*\s*(?:{secciones})[ \t]*(?::|\n)|\Z)", bloque
        ):
            campos[parte[1].lower()] = parte[2].strip()
        for clave, titulo in TITULOS_SECCION.items():
            antes = actual.get(clave, "")
            nuevo = campos.get(titulo.lower(), antes)
            if nuevo == antes and antes:
                for diff in ed.diferencias:
                    a, b = diff["antes"], diff["despues"]
                    if len(a) >= 8 and b and a in antes and "\n" not in a + b and ed.base.texto.count(a) == 1:
                        nuevo = nuevo.replace(a, b)
            if nuevo and nuevo != antes:
                cambios.append(
                    {
                        "codigo": f.codigo,
                        "version": f.version_publicada_id,
                        "campo": clave,
                        "antes": antes,
                        "despues": nuevo,
                    }
                )
    return cambios


@transaction.atomic
def crear(proceso, serie, titulo, nombre, datos, autor, restaurar=None):
    texto = restaurar.texto if restaurar else leer(nombre, datos)
    Proceso.objects.select_for_update().get(pk=proceso.pk)
    registros = Edicion.objects.filter(proceso=proceso, serie=serie)
    if registros.filter(estado__in=["borrador", "revision"]).exists():
        raise ValidationError("Ya hay una versión en preparación. Revísela o descártela primero.")
    base = registros.filter(estado="publicada").order_by("-numero").first()
    huella = sha256(datos).hexdigest()
    if not restaurar and Edicion.objects.filter(huella=huella).exclude(estado="rechazada").exists():
        raise ValidationError("Este archivo ya está registrado. Para recuperar una versión use Restaurar.")
    if base and base.texto.split() == texto.split() and not restaurar:
        raise ValidationError("El texto coincide con la versión vigente.")
    ed = Edicion(
        proceso=proceso,
        serie=serie,
        titulo=base.titulo if base else titulo,
        nombre=Path(nombre).name,
        archivo=datos,
        huella=huella,
        texto=texto,
        base=base,
        autor=autor,
        diferencias=comparar(base.texto if base else "", texto),
    )
    if restaurar:
        if not base or restaurar.numero >= base.numero:
            raise ValidationError("Seleccione una versión anterior.")
        ed.motivo = f"Restauración de la versión {restaurar.numero}"
        inversos = {}
        for v in registros.filter(numero__gt=restaurar.numero).order_by("-numero").defer("archivo"):
            for c in v.cambios:
                llave = (c["codigo"], c["campo"])
                inversos.setdefault(llave, dict(c, antes=c["despues"]))["despues"] = c["antes"]
        vigentes = {f.codigo: f for f in fichas(proceso)}
        for (codigo, campo), c in inversos.items():
            f = vigentes.get(codigo)
            if not f or f.version_publicada.contenido.get(campo, "") != c["antes"]:
                raise ValidationError(f"{codigo} fue modificada por otra vía. Revise el cambio manualmente.")
            if c["antes"] != c["despues"]:
                ed.cambios.append(dict(c, version=f.version_publicada_id))
    else:
        ed.cambios = propuestas(ed)
    ed.save()
    return ed


def comprobar(ed, cambios):
    if not isinstance(cambios, list) or len(cambios) > 250:
        raise ValidationError("Lista de cambios inválida.")
    afectadas = {}
    vistos = set()
    for c in cambios:
        if not isinstance(c, dict) or not isinstance(c.get("codigo"), str) or not isinstance(c.get("campo"), str):
            raise ValidationError("Indique ficha y sección.")
        codigo, campo = c["codigo"], c["campo"]
        valor = c.get("despues")
        if (
            campo not in TITULOS_SECCION
            or (codigo, campo) in vistos
            or not isinstance(valor, str)
            or len(valor) > 30000
        ):
            raise ValidationError("Sección incorrecta, demasiado extensa o repetida.")
        vistos.add((codigo, campo))
        if codigo not in afectadas:
            f = fichas(ed.proceso).select_for_update(of=("self",)).filter(codigo=codigo).first()
            if not f or f.estado_revision != "publicada" or f.tiene_cambios_sin_publicar:
                raise ValidationError(f"{codigo} no está disponible o tiene un borrador pendiente.")
            afectadas[codigo] = f
        f = afectadas[codigo]
        if f.version_publicada_id != c.get("version") or getattr(f, campo) != c.get("antes"):
            raise ValidationError(f"{codigo} cambió desde la propuesta. Vuelva a comparar.")
        if valor.strip() == c["antes"].strip():
            raise ValidationError(f"No hay cambios en {codigo} · {campo}.")
        setattr(f, campo, valor.strip())
        c.clear()
        c.update(
            codigo=codigo,
            campo=campo,
            version=f.version_publicada_id,
            antes=f.version_publicada.contenido.get(campo, ""),
            despues=valor.strip(),
        )
    for f in afectadas.values():
        errores = errores_de_ficha(f)
        if errores:
            raise ValidationError(errores)
    return afectadas.values()


def aprobar(ed, usuario):
    if ed.autor_id == usuario.pk:
        raise ValidationError("Debe aprobar una persona distinta del autor.")
    ed.numero = (ed.base.numero if ed.base else 0) + 1
    for f in comprobar(ed, ed.cambios):
        f.fuente = f"{ed.titulo} · v{ed.numero} · {ed.nombre}"
        f.actualizada_por = ed.autor
        publicar(f, usuario, f"Documento #{ed.pk} · {ed.motivo}", indexar_en_segundo_plano=False)
    ed.estado = "publicada"
    ed.publicada = timezone.now()
    ed.revisor = usuario
    ed.save()
