import uuid

import pytest
from django.urls import reverse

from apps.analitica.models import Consulta
from apps.conocimiento.models import Ficha
from apps.conocimiento.services.publicacion import publicar
from apps.dialogo.orquestador import Orquestador
from apps.nlu.services import extraer_entidades, normalizar_consulta

pytestmark = pytest.mark.django_db


def test_contexto(ficha_publicada, sesion):
    o = Orquestador(registrar=False)
    o.responder(sesion, "Fotos", ficha_elegida=ficha_publicada.codigo)
    respuesta = o.responder(sesion, "¿Y cuánto cuesta?")
    assert "5.00" in respuesta.texto
    assert "4 cm" not in respuesta.texto
    assert extraer_entidades(normalizar_consulta("convalidación externa")) == {"tipo_traslado": "externo"}


def test_aprendizaje(como, editor, revisor, lector, ficha_publicada, sesion):
    c = Consulta.objects.create(sesion=sesion, pregunta="¿Qué abono por el trámite fotográfico?", via="rag", util=False)
    url = reverse("aprendizaje-list")
    datos = {"consulta": c.pk, "pregunta": c.pregunta, "ficha": ficha_publicada.pk, "seccion": "pago"}
    assert como(lector).post(url, datos, format="json").status_code == 403
    assert como(editor).post(url, {**datos, "pregunta": "DNI 12345678"}, format="json").status_code == 400
    assert como(editor).post(url, datos, format="json").status_code == 201
    resolver = reverse("aprendizaje-resolver", args=[c.aprendizaje.pk])
    assert como(editor).post(resolver, {"accion": "aprobar"}, format="json").status_code == 403
    assert como(revisor).post(resolver, {"accion": "aprobar"}, format="json").status_code == 204
    o = Orquestador(registrar=False)
    assert "5.00" in o.responder(sesion, c.pregunta).texto
    ficha_publicada.pago = "S/ 8.00"
    publicar(ficha_publicada, revisor, indexar_en_segundo_plano=False)
    assert "8.00" in o.responder(uuid.uuid4(), c.pregunta).texto
    assert como(revisor).post(resolver, {"accion": "retirar"}, format="json").status_code == 204


def test_seleccion_traslado():
    fichas = [Ficha(codigo=c, fase=4) for c in ("TRA_I04", "TRA_X04")]
    assert Orquestador._elegir_ficha(fichas, {"tipo_traslado": "externo"}).codigo == "TRA_X04"
    assert Orquestador._elegir_ficha(fichas, {"fase": 4}) is None
