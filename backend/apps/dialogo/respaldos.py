"""Comprueba si una sección respalda el aspecto que se pregunta."""

import re

from comun.texto import tokenizar

# Un pago ordinario no respalda un descuento, una sanción ni una devolución.
CONDICIONES_DE_PAGO = (
    re.compile(r"\b(?:multas?|recargos?|penalidad(?:es)?)\b"),
    re.compile(r"\b(?:descuentos?|rebajas?)\b"),
    re.compile(r"\b(?:reembols\w*|devoluci\w*|devuelv\w*)\b"),
)
_PAGO = re.compile(r"\b(?:pag\w*|dinero|monto|tasa|costo|arancel|tarifa)\b")

_TERMINOS_GENERALES = frozenset(
    "quiero puedo podria puede podre necesito saber indicar digame ayudeme solicito solicitar pido "
    "tramite tramitar obtener informacion consulta consultar corresponde exige aplica realiza realizar "
    "hacer hago cuanto cuantos cuantas que cuando donde quien cual como paso fase etapa debo favor "
    "tengo tiene tendria universidad universitario udh programa academico".split()
)


def aspecto_pago(pregunta: str) -> re.Pattern | None:
    multa, descuento, devolucion = CONDICIONES_DE_PAGO
    patrones = (multa, descuento, devolucion) if _PAGO.search(pregunta) else (multa, descuento)
    return next((patron for patron in patrones if patron.search(pregunta)), None)


def _raices(texto: str) -> set[str]:
    return {
        palabra[:5]
        for palabra in tokenizar(texto)
        if palabra not in _TERMINOS_GENERALES and len(palabra) >= 4 and palabra.isalpha()
    }


def respalda(pregunta: str, titulo: str, texto: str, aspecto: re.Pattern | None) -> bool:
    consulta = _raices(pregunta)
    coincidencias_texto = consulta & _raices(texto)
    coincidencias = coincidencias_texto | (consulta & _raices(titulo))
    if aspecto:
        # Debe figurar en el dato publicado, además de coincidir con el contexto del trámite.
        return bool(aspecto.search(texto) and len(coincidencias) >= 2)
    return bool(coincidencias_texto) and (len(consulta) < 4 or len(coincidencias) >= 2)
