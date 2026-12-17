import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from apps.conocimiento.models import Ficha, Proceso
from apps.conocimiento.services.publicacion import publicar
from apps.dialogo.models import Conversacion
from apps.dialogo.orquestador import Orquestador
from apps.dialogo.router import Via

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("modalidad,prefijo", [("tesis", "TES"), ("TSP", "TSP")])
def test_modalidad_conserva_pregunta(programa, sesion, modalidad, prefijo):
    proceso = Proceso.objects.create(programa=programa, clave="titulo_" + prefijo.lower(), nombre=modalidad)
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
    assert "12 días" in o.responder(sesion, "¿Y el plazo?").texto
    Conversacion.objects.filter(sesion=sesion).update(actualizada=timezone.now() - timezone.timedelta(hours=1))
    assert o.responder(sesion, pregunta).via == Via.ACLARACION


def test_gemini_sin_clave(settings):
    settings.LLM = {**settings.LLM, "API_KEY": ""}
    with pytest.raises(CommandError, match="LLM_API_KEY"):
        call_command("verificar_gemini")
