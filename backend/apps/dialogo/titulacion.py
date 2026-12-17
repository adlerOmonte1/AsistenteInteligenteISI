"""Selección de modalidad y fase sin inferir una modalidad a partir del número."""

import re

from apps.nlu.services import extraer_entidades

from .contexto import fase_implicita, seccion

MODALIDADES = {"TES": "Sustentación de tesis", "TSP": "Suficiencia profesional"}


def modalidad(texto):
    tesis = bool(re.search(r"\b(tesis|objetante|pre ?sustent\w*)\b", texto))
    tsp = "suficiencia" in texto
    if not tesis and not tsp:
        fase = extraer_entidades(texto).get("fase")
        if (
            ("apto" in texto and fase == 6)
            or ("optar" in texto and "titulo" in texto and fase == 8)
            or re.search(r"aprob\w*.*trabajo.*ejecut", texto)
        ):
            return "TSP"
    if tesis == tsp:
        return None
    return "TES" if tesis else "TSP"


def destino(texto, prefijo):
    campo = seccion(texto)
    fase = extraer_entidades(texto).get("fase")
    if prefijo == "TES":
        if "antes de la fase 1" in texto:
            return 0, "TES_ruta_academica", "requisitos"
        if re.search(r"\bya (?:tengo|me designaron).*objetante\b", texto) and "sigue" in texto:
            return 3, "TES_fase", "pasos"
        if "asesor" in texto and re.search(r"cuanto dura|vigencia", texto):
            return 1, "TES_plazo", "plazo"
        if "originalidad" in texto and re.search(r"quien emite|quien da", texto):
            return 3, "TES_requisitos", "requisitos"
        if "tres jurados" in texto and "quienes" in texto:
            return 6, "TES_requisitos", "requisitos"
        if "fotos" in texto or re.search(r"entregan.*(?:grado|titulo)", texto):
            if "fotos" in texto:
                return 9, "TES_requisitos", "requisitos"
            return 9, "TES_plazo", "plazo"
        if "facultad" in texto and re.search(r"donde queda|ubicacion|direccion", texto):
            return 0, "TES_correo", "enviar_a"
        if fase is None and "correo" in texto and "requisitos" in texto and "conformidad del asesor" not in texto:
            return 0, "TES_correo", "enviar_a"
    if fase is None:
        if prefijo == "TSP" and re.search(r"aprob\w*.*trabajo.*ejecut", texto):
            return 3, "TSP_ejecucion_trabajo", "plazo"
        if "declarar apto" in texto and "bachiller" in texto:
            return (
                (7, "TES_ruta_academica", "requisitos")
                if prefijo == "TES"
                else (6, "TSP_requisitos_fase", "requisitos")
            )
        if "repositorio" in texto and re.search("que envio|que mando|que presento", texto):
            return (9, "TES_requisitos", "requisitos") if prefijo == "TES" else (8, "TSP_repositorio", "requisitos")
        if "conformidad del asesor" in texto and prefijo == "TES" and "informe final" in texto:
            fase = 4
        if fase is None and re.search("aproba.*trabajo", texto) and "final" not in texto:
            fase = 3
        if prefijo == "TES" and re.search("cuantas fases|informacion general|ruta completa", texto):
            return 0, "TES_info_general", None
        if prefijo == "TSP":
            if re.search("experiencia|años|ordenes de servicio|boletas de haberes", texto):
                return 0, "TSP_experiencia_previa", None
            if re.search("seguimiento|como sigo|entrega.*titulo", texto):
                return 8, "TSP_seguimiento", None
        if re.search("ya (?:aprobe la pre ?sustentacion|pre ?sustente)", texto):
            return 7, "TES_fase", None
        if fase is None:
            fase = fase_implicita(prefijo + "_", texto)
        if fase is None and "asesor" in texto and "design" in texto:
            fase = 1
        if fase is None and "informe final" in texto and re.search(r"aproba\w*", texto):
            fase = 5
        if fase is None and "declarar apto" in texto:
            fase = 7 if prefijo == "TES" else 6
    if fase is None:
        return None
    if "cuanto dura" in texto or "subsanar" in texto:
        campo = "plazo"
    if "numero" in texto and "consult" in texto:
        campo = "enviar_a"
    nombres = {
        "TES": {"requisitos": "requisitos", "plazo": "plazo", "pago": "costo", "enviar_a": "correo"},
        "TSP": {"requisitos": "requisitos_fase", "plazo": "plazo_fase", "pago": "costo_fase", "enviar_a": "contacto"},
    }
    nombre = nombres[prefijo].get(campo, "fase" if prefijo == "TES" else "pasos_fase")
    if prefijo == "TSP" and "subsanar" in texto:
        nombre = "observaciones"
    return fase, prefijo + "_" + nombre, campo
