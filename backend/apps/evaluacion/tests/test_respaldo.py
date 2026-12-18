import json
import uuid
from pathlib import Path

import pytest
from django.core.management import call_command

from apps.dialogo.orquestador import Orquestador
from apps.evaluacion.models import CasoEvaluacion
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

    casos_tramites = CasoEvaluacion.objects.filter(codigo__in=["TES_Q08", "CPP_Q20", "CPP_Q21"])
    assert casos_tramites.count() == 3
    for caso in casos_tramites:
        respuesta = orquestador.responder(uuid.uuid4(), caso.pregunta)
        assert [f["codigo"] for f in respuesta.fichas] == [caso.ficha_esperada]
        assert respuesta.intent == caso.intent_esperado
        assert clave_contenida(respuesta.texto, caso.respuesta_clave), respuesta.texto
        if caso.codigo == "CPP_Q21":
            assert "convalidación por experiencia laboral" in respuesta.texto
            assert "si son hábiles o calendario" in respuesta.texto
            assert "pendiente de confirmación" in respuesta.texto

    practica_regular = orquestador.responder(
        uuid.uuid4(), "¿Cuántos días tengo para presentar el informe final de prácticas?"
    )
    assert [f["codigo"] for f in practica_regular.fichas] == ["PPP_E04"]

    correo_practicas = CasoEvaluacion.objects.get(codigo="PPP_Q22")
    respuesta = orquestador.responder(uuid.uuid4(), correo_practicas.pregunta)
    assert [f["codigo"] for f in respuesta.fichas] == ["PPP_E03"]
    assert clave_contenida(respuesta.texto, correo_practicas.respuesta_clave)
    assert "Anexos 10 y 07" in respuesta.texto

    for codigo in ("TRA_Q12", "TRA_Q29", "TRA_Q30"):
        caso = CasoEvaluacion.objects.get(codigo=codigo)
        respuesta = orquestador.responder(uuid.uuid4(), caso.pregunta)
        assert respuesta.via.value == "aclaracion"
        assert respuesta.intent == caso.intent_esperado
        assert not respuesta.fichas
