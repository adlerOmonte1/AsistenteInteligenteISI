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

    chat_horas = uuid.uuid4()
    horas = orquestador.responder(chat_horas, "Dime cuántas horas son para las Prácticas Pre Profesionales")
    assert horas.texto == "Las prácticas preprofesionales requieren **600 horas efectivas**."
    assert [f["codigo"] for f in horas.fichas] == ["PPP_E00"]
    detalle = next(o for o in horas.opciones if o["etiqueta"] == "Ver detalles del trámite")
    ampliada = orquestador.responder(chat_horas, detalle["etiqueta"], ficha_elegida=detalle["ficha"])
    assert "**Requisitos:**" in ampliada.texto and "Carta de presentación" in ampliada.texto
    assert orquestador.responder(chat_horas, "más detalles").texto == ampliada.texto

    precio = orquestador.responder(uuid.uuid4(), "¿Cuál es el precio para sacar el Bachiller?")
    assert precio.intent == "BAC_costo"
    assert [f["codigo"] for f in precio.fichas] == ["BAC_P01"]
    assert "No se indica en las fuentes oficiales" in precio.texto
    assert "**Requisitos:**" not in precio.texto and "ana.trujillo@" not in precio.texto

    fotos_id = uuid.uuid4()
    fotos = orquestador.responder(fotos_id, "¿Qué fotos piden?")
    assert fotos.via.value == "aclaracion" and not fotos.fichas
    assert {o["etiqueta"] for o in fotos.opciones} == {"Bachiller", "Sustentación de tesis", "Suficiencia profesional"}
    fotos_tesis = orquestador.responder(fotos_id, "Me refiero a mi tesis")
    assert [f["codigo"] for f in fotos_tesis.fichas] == ["TES_F09"]
    assert "fotos tamaño pasaporte" in fotos_tesis.texto

    presustentacion = orquestador.responder(uuid.uuid4(), "Mi informe quedó observado en presustentación")
    assert [f["codigo"] for f in presustentacion.fichas] == ["TES_F06"]
    assert "no especifica un plazo" in presustentacion.texto and "30 días" not in presustentacion.texto

    jurados_id = uuid.uuid4()
    jurados = orquestador.responder(jurados_id, "¿Cómo tramito la designación de mis jurados?")
    assert jurados.via.value == "aclaracion"
    plan = orquestador.responder(jurados_id, "Suficiencia profesional, el plan")
    assert [f["codigo"] for f in plan.fichas] == ["TSP_F02"]

    evaluacion_id = uuid.uuid4()
    evaluacion = orquestador.responder(evaluacion_id, "¿Qué lleva la ficha de evaluación?")
    assert evaluacion.via.value == "aclaracion" and not evaluacion.fichas
    expediente = orquestador.responder(evaluacion_id, "Convalidación por experiencia laboral")
    assert [f["codigo"] for f in expediente.fichas] == ["CPP_E01"]
    assert "con cargo y firma" in expediente.texto

    empleo = orquestador.responder(uuid.uuid4(), "¿Mi trabajo debe ser de mi carrera?")
    assert [f["codigo"] for f in empleo.fichas] == ["CPP_E00"]
    assert "Si se refiere a convalidar prácticas" in empleo.texto
    assert "labores vinculadas a la especialidad" in empleo.texto

    certificado = orquestador.responder(uuid.uuid4(), "¿Cuánto sale el certificado de estudios para traslado externo?")
    assert [f["codigo"] for f in certificado.fichas] == ["TRA_X01"]
    assert "S/ 50.00" in certificado.texto and "S/ 5.00" in certificado.texto
    assert "vigencia de esos importes" in certificado.texto and "**Requisitos:**" not in certificado.texto

    fases = orquestador.responder(uuid.uuid4(), "¿Cuántas fases tiene la titulación por tesis en total?")
    assert fases.texto == "La titulación por tesis tiene **9 fases**."

    informe_id = uuid.uuid4()
    informe = orquestador.responder(informe_id, "El informe")
    tesis = next(o for o in informe.opciones if o["etiqueta"] == "Tesis")
    aclaracion = orquestador.responder(informe_id, tesis["mensaje"])
    assert aclaracion.via.value == "aclaracion"
    assert {o["ficha"] for o in aclaracion.opciones} == {"TES_F03", "TES_F05", "TES_F06"}

    for pregunta, codigo, dato in (
        ("¿Quiénes son los tres jurados?", "TES_F06", "no identifica quiénes son"),
        ("¿De qué es la boleta de pago de la fase 7?", "TES_F07", "sin aclarar a qué pago corresponde"),
    ):
        respuesta = orquestador.responder(uuid.uuid4(), pregunta)
        assert [f["codigo"] for f in respuesta.fichas] == [codigo]
        assert dato in respuesta.texto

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
