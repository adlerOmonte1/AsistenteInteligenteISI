from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from docx import Document

from apps.recuperacion.models import SeccionIndexada

from ..services.publicacion import publicar

pytestmark = pytest.mark.django_db


def test_identificacion_y_fase(como, editor, revisor, ficha_publicada):
    cliente = como(editor)
    doc = Document()
    doc.add_paragraph("FASE 2: Fotografía para la obtención del grado de bachiller")
    pago = doc.add_paragraph("PAGO S/ 8.00")

    def archivo():
        datos = BytesIO()
        doc.save(datos)
        return SimpleUploadedFile("guia.docx", datos.getvalue())

    ed = cliente.post(
        reverse("edicion-list"),
        {"proceso": ficha_publicada.proceso_id, "titulo": "Fotos", "archivo": archivo()},
        format="multipart",
    ).json()
    assert ed["cambios"][0]["despues"] == "S/ 8.00"
    assert resolver(cliente, ed, "enviar").status_code == 200
    assert resolver(como(revisor), ed, "aprobar").status_code == 200
    pago.text = "PAGO S/ 9.00"
    r = cliente.post(reverse("edicion-identificar"), {"archivo": archivo()}, format="multipart")
    assert r.json() == {"id": ed["id"]}


def subir(cliente, ficha, texto):
    documento = Document()
    documento.add_paragraph("BAC_P02")
    documento.add_paragraph("Pago: " + texto)
    datos = BytesIO()
    documento.save(datos)
    return cliente.post(
        reverse("edicion-list"),
        {"proceso": ficha.proceso_id, "titulo": "Fotos", "archivo": SimpleUploadedFile("norma.docx", datos.getvalue())},
        format="multipart",
    )


def resolver(cliente, ed, accion, **extra):
    return cliente.post(
        reverse("edicion-resolver", args=[ed["id"]]),
        {"accion": accion, "motivo": "Actualización", "cambios": ed["cambios"], **extra},
        format="json",
    )


def test_versiones(api, como, editor, revisor, lector, ficha_publicada):
    f = ficha_publicada
    a, b = como(editor), como(revisor)
    assert subir(como(lector), f, "S/ 7.00").status_code == 403
    ed = subir(a, f, "S/ 7.00").json()
    assert ed["cambios"][0]["despues"] == "S/ 7.00"
    assert api.get(reverse("edicion-archivo", args=[ed["id"]])).status_code == 404
    assert resolver(a, ed, "enviar").status_code == 200
    assert resolver(a, ed, "aprobar").status_code == 403
    assert resolver(b, ed, "rechazar", observacion="Revisar monto").status_code == 200
    assert resolver(a, ed, "enviar").status_code == 200
    f.refresh_from_db()
    assert "5.00" in f.version_publicada.contenido["pago"]
    assert resolver(b, ed, "aprobar").status_code == 200
    assert subir(a, f, "S/ 7.00").status_code == 400
    v2 = subir(a, f, "S/ 9.00").json()
    assert v2["diferencias"][0]["antes"] == "Pago: S/ 7.00"
    assert resolver(a, v2, "enviar").status_code == 200
    assert resolver(b, v2, "aprobar").status_code == 200
    assert SeccionIndexada.objects.filter(ficha=f, vigente=True, texto__contains="9.00").exists()
    v3 = a.post(reverse("edicion-restaurar", args=[ed["id"]]), {}, format="json").json()
    assert resolver(a, v3, "enviar").status_code == 200
    assert resolver(b, v3, "aprobar").status_code == 200
    f.refresh_from_db()
    assert f.version_publicada.contenido["pago"] == "S/ 7.00"
    assert not SeccionIndexada.objects.filter(ficha=f, vigente=True, texto__contains="9.00").exists()
    assert [x["numero"] for x in api.get(reverse("edicion-publicadas")).json()] == [3, 2, 1]


def test_conflicto(como, revisor, editor, ficha_publicada):
    f = ficha_publicada
    cliente = como(revisor)
    ed = subir(cliente, f, "S/ 8.00").json()
    assert resolver(cliente, ed, "enviar").status_code == 200
    assert resolver(cliente, ed, "aprobar").status_code == 400
    assert resolver(cliente, ed, "rechazar", observacion="corregir").status_code == 200
    assert resolver(cliente, ed, "descartar").status_code == 200
    ed = subir(como(editor), f, "S/ 10.00").json()
    assert resolver(como(editor), ed, "enviar").status_code == 200
    f.pago = "Otro valor"
    publicar(f, None, indexar_en_segundo_plano=False)
    assert resolver(cliente, ed, "aprobar").status_code == 400
    f.refresh_from_db()
    assert f.version_publicada.contenido["pago"] == "Otro valor"
