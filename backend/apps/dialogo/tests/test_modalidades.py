import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from apps.conocimiento.models import Ficha, Proceso
from apps.conocimiento.services.publicacion import publicar
from apps.dialogo.models import Conversacion
from apps.dialogo.orquestador import Orquestador
from apps.dialogo.router import Via
from apps.dialogo.titulacion import modalidad
from apps.nlu.services import normalizar_consulta

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "pregunta,esperada",
    [
        ("¿Cuánto cuesta el apto para sustentación de la fase 6?", "TSP"),
        ("¿Qué necesito para optar mi título en la fase 8?", "TSP"),
        ("Después de aprobar el trabajo, ¿cuánto tiempo tengo para ejecutarlo?", "TSP"),
        ("¿Cuánto cuesta la fase 6?", None),
        ("¿Qué necesito para la fase 8?", None),
    ],
)
def test_modalidad_requiere_una_etapa_distintiva(pregunta, esperada):
    assert modalidad(normalizar_consulta(pregunta)) == esperada


@pytest.mark.parametrize("modalidad,prefijo", [("tesis", "TES"), ("TSP", "TSP")])
def test_modalidad_conserva_pregunta(programa, sesion, modalidad, prefijo):
    proceso = Proceso.objects.create(programa=programa, clave="titulo_" + prefijo.lower(), nombre=modalidad)
    otro = "TSP" if prefijo == "TES" else "TES"
    otro_proceso = Proceso.objects.create(programa=programa, clave="titulo_" + otro.lower(), nombre=otro)
    publicar(
        Ficha.objects.create(
            proceso=otro_proceso,
            codigo=otro + "_F04",
            fase=4,
            titulo="Otro informe",
            requisitos="Requisito de otra modalidad",
            fuente="Fuente",
        ),
        None,
        indexar=False,
    )
    f = Ficha.objects.create(
        proceso=proceso,
        codigo=prefijo + "_F04",
        fase=4,
        titulo="Informe",
        requisitos="Presentar informe",
        plazo="12 días",
        fuente="Fuente",
    )
    publicar(f, None, indexar=False)
    o = Orquestador(registrar=False)
    pregunta = "¿Qué requisitos hay en la fase 4?"
    assert o.responder(sesion, pregunta).via == Via.ACLARACION
    r = o.responder(sesion, modalidad)
    assert r.fichas[0]["codigo"] == f.codigo
    assert "Presentar informe" in r.texto and "12 días" not in r.texto
    assert "Requisito de otra modalidad" not in r.texto
    assert "12 días" in o.responder(sesion, "¿Y el plazo?").texto
    Conversacion.objects.filter(sesion=sesion).update(actualizada=timezone.now() - timezone.timedelta(hours=1))
    assert o.responder(sesion, pregunta).via == Via.ACLARACION


@pytest.mark.parametrize("respuesta,etapa", [("del plan", 2), ("informe final", 4), ("fase 4", 4)])
def test_jurados_tsp_conserva_etapa(programa, sesion, respuesta, etapa):
    proceso = Proceso.objects.create(programa=programa, clave="titulo_tsp", nombre="Suficiencia profesional")
    for fase, requisito in [(2, "Plan en Word"), (4, "Informe final en Word")]:
        ficha = Ficha.objects.create(
            proceso=proceso,
            codigo=f"TSP_F{fase:02}",
            fase=fase,
            titulo=f"Jurados de fase {fase}",
            requisitos=requisito,
            fuente="Fuente",
        )
        publicar(ficha, None, indexar=False)

    o = Orquestador(registrar=False)
    aclaracion = o.responder(sesion, "¿Cómo designo jurados para suficiencia profesional?")
    assert aclaracion.via == Via.ACLARACION
    assert {opcion["ficha"] for opcion in aclaracion.opciones} == {"TSP_F02", "TSP_F04"}
    resultado = o.responder(sesion, respuesta)
    assert resultado.fichas[0]["codigo"] == f"TSP_F{etapa:02}"
    esperado, distinto = (
        ("Plan en Word", "Informe final en Word") if etapa == 2 else ("Informe final en Word", "Plan en Word")
    )
    assert esperado in resultado.texto and distinto not in resultado.texto


def test_gemini_sin_clave(settings):
    settings.LLM = {**settings.LLM, "API_KEY": ""}
    with pytest.raises(CommandError, match="LLM_API_KEY"):
        call_command("verificar_gemini")
