"""Textos que arma la vía determinista a partir de una versión publicada de ficha."""

import re

from apps.conocimiento.models import SECCIONES, TITULOS_SECCION, Ficha

AVISO_PENDIENTE = (
    "Parte de esta información aún no ha sido confirmada por la Coordinación del programa. "
    "Le recomendamos verificarla antes de iniciar el trámite."
)
NO_INDICADO = "No se indica en las fuentes oficiales del programa; consúltelo con la Coordinación."
SIN_RESPALDO = "No encontré ese dato en la información oficial disponible."
NO_ENTENDIDO = (
    f"{SIN_RESPALDO} ¿Podría reformular su consulta "
    "indicando el trámite (prácticas, bachiller, título o traslado) y la fase?"
)
PREGUNTA_DESAMBIGUACION = "¿Su consulta se refiere a alguno de estos temas?"


def horas_practicas(contenido: dict) -> str:
    dato = re.search(r"\b\d+\s+horas\s+efectivas\b", contenido.get("informacion_adicional") or "", re.I)
    if not dato:
        return SIN_RESPALDO
    aviso = f"\n\n_{AVISO_PENDIENTE}_" if contenido.get("estado_dato") == Ficha.EstadoDato.PENDIENTE else ""
    return f"Las prácticas preprofesionales requieren **{dato[0]}**.{aviso}"


def ficha_general_tesis(contenido: dict, *, atencion: bool) -> str | None:
    informacion = contenido.get("informacion_adicional") or ""
    if atencion:
        areas = re.findall(r"Area:\s*([^\n]+)\s*\n\s*-\s*Atiende:\s*([^\n]+)", informacion, re.I)
        if areas:
            return "\n".join(f"- **{area.strip()}** emite {documento.strip().lower()}." for area, documento in areas)
    elif cantidad := re.search(r"\b\d+\s+fases\b", informacion, re.I):
        return f"La titulación por tesis tiene **{cantidad[0]}**."
    return None


def _es_no_indicado(valor: str) -> bool:
    return valor.strip().lower().startswith(("no indicado", "no indicada"))


def titulo_de_codigo(codigo: str, proceso_id: int | None = None) -> str | None:
    qs = Ficha.objects.filter(codigo=codigo.strip(), version_publicada__isnull=False, reemplazada_por__isnull=True)
    if proceso_id:
        qs = qs.filter(proceso_id=proceso_id)
    ficha = qs.first()
    return ficha.version_publicada.contenido.get("titulo") if ficha else None


def componer(contenido: dict, secciones: list[str] | None = None, proceso_id: int | None = None) -> str:
    elegidas = [s for s in (secciones or SECCIONES) if s in TITULOS_SECCION] or list(SECCIONES)
    if contenido["codigo"] == "BAC_P01" and elegidas == ["pago"]:
        if (contenido.get("pago") or "").strip().lower().rstrip(".") in {"", "no indicado", "no indicada"}:
            return (
                "No se indica en las fuentes oficiales el costo del grado de Bachiller. "
                "Confirme el importe con Coordinación."
            )
    partes = [f"**{contenido['titulo']}** ({contenido['codigo']})"]
    if contenido.get("estado_dato") == Ficha.EstadoDato.PENDIENTE:
        partes.append(f"_{AVISO_PENDIENTE}_")

    for seccion in elegidas:
        valor = (contenido.get(seccion) or "").strip()
        if not valor:
            continue
        if seccion == "siguiente_fase":
            referencia = re.fullmatch(r"\[([A-Z]{3}_[A-Z0-9_]*[A-Z]\d{2})\]\([^)]*\.md\)", valor)
            codigo = referencia[1] if referencia else valor
            titulo = titulo_de_codigo(codigo, proceso_id)
            if titulo:
                valor = titulo
            elif referencia:
                valor = "La siguiente fase aún no está publicada."
        elif _es_no_indicado(valor) and valor.rstrip(".").strip().lower() in ("no indicado", "no indicada"):
            valor = NO_INDICADO
        partes.append(f"**{TITULOS_SECCION[seccion]}:**\n{valor}")
        if (
            seccion == "pago"
            and contenido["codigo"] in {"TRA_I01", "TRA_X01"}
            and contenido.get("estado_dato") == Ficha.EstadoDato.PENDIENTE
            and re.search(r"S/\s*\d", valor)
        ):
            partes.append("La vigencia de esos importes está pendiente de confirmación con Coordinación.")

    # En una respuesta puntual (solo «Pago», por ejemplo) la información adicional sobra.
    if not secciones and (contenido.get("informacion_adicional") or "").strip():
        partes.append(f"**{TITULOS_SECCION['informacion_adicional']}:**\n{contenido['informacion_adicional'].strip()}")

    partes.append(f"_Fuente: {contenido.get('fuente', 'no indicada')}._")
    return "\n\n".join(partes)
