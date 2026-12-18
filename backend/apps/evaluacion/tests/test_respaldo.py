import json
import uuid
from pathlib import Path

import pytest
from django.core.management import call_command

from apps.dialogo.orquestador import Orquestador
from apps.evaluacion.services import clave_contenida
from comun.texto import normalizar

CASOS = json.loads(Path(__file__).with_name("casos_respaldo.json").read_text(encoding="utf-8-sig"))


def cumple(respuesta, caso):
    fichas = [f["codigo"] for f in respuesta.fichas]
    if caso["tipo"] == "sin_respaldo":
        aviso = any(
            indicador in normalizar(respuesta.texto)
            for indicador in ("no encontr", "no indicado", "no se indica", "no figura", "no esta documentad")
        )
        return aviso and fichas == ([caso["ficha"]] if caso.get("ficha") else [])
    return (
        caso["ficha"] in fichas
        and clave_contenida(respuesta.texto, caso["clave"])
        and (not caso.get("omitir") or caso["omitir"] not in respuesta.texto)
    )


@pytest.mark.django_db
def test_respaldo_y_reformulaciones_con_las_fichas_publicadas(settings):
    settings.LLM = {**settings.LLM, "PROVEEDOR": "local"}
    settings.EMBEDDINGS = {**settings.EMBEDDINGS, "PROVEEDOR": "local"}
    call_command("importar_conocimiento")
    orquestador = Orquestador(registrar=False)
    fallos = []
    for caso in CASOS:
        respuesta = orquestador.responder(uuid.uuid4(), caso["pregunta"])
        if not cumple(respuesta, caso):
            fallos.append((caso["pregunta"], respuesta.texto))
    assert not fallos, fallos
