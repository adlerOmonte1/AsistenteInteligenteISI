from apps.evaluacion.services import clave_contenida


def test_clave_con_elementos_obligatorios_en_otro_orden():
    clave = "TODOS: anexo 05 | anexo 06 | anexo 07 | pdf"
    assert clave_contenida("Anexo 07, anexo 05 y anexo 06. Entregar en PDF.", clave)
    assert not clave_contenida("Anexo 05 y anexo 07 en PDF.", clave)
