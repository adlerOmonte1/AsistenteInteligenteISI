"""Extracción local. Los adjuntos se tratan únicamente como datos."""

import io
import os
import sys
import zipfile
from pathlib import Path

from rest_framework.exceptions import ValidationError


def ocr(imagen):
    import tesserocr

    rutas = [Path(sys.prefix) / "ocr", *Path("/usr/share/tesseract-ocr").glob("*/tessdata")]
    ruta = os.getenv("TESSDATA_PREFIX") or next((str(r) for r in rutas if (r / "spa.traineddata").exists()), None)
    if not ruta:
        raise ValidationError("Falta instalar spa.traineddata para reconocer texto en español.")
    if imagen.width * imagen.height > 24000000:
        raise ValidationError("La imagen supera 24 megapíxeles.")
    return tesserocr.image_to_text(imagen.convert("RGB"), lang="spa", path=ruta)


def leer(nombre, datos):
    from docx import Document
    from docx.oxml.ns import qn
    from PIL import Image
    from pypdf import PdfReader

    if not datos or len(datos) > 10 * 1024 * 1024:
        raise ValidationError("Seleccione un archivo de hasta 10 MB.")
    ext = Path(nombre).suffix.lower()
    buffer = io.BytesIO(datos)
    lineas = []
    try:
        if ext == ".docx":
            with zipfile.ZipFile(buffer) as z:
                if sum(x.file_size for x in z.infolist()) > 50_000_000:
                    raise ValidationError("Word supera 50 MB descomprimido.")
            doc = Document(buffer)
            for p in doc.element.body.iter(qn("w:p")):
                if any(a.tag.endswith("}Fallback") for a in p.iterancestors()):
                    continue
                if next(p.iter(qn("w:txbxContent")), None) is None:
                    lineas.append("".join(t.text or "" for t in p.iter(qn("w:t"))))
        elif ext == ".pdf" and datos.startswith(b"%PDF"):
            pdf = PdfReader(buffer)
            if len(pdf.pages) > 100:
                raise ValidationError("El PDF supera 100 páginas.")
            for i, page in enumerate(pdf.pages):
                texto = page.extract_text() or ""
                if not texto.strip() and page.images.keys():
                    import pypdfium2

                    with pypdfium2.PdfDocument(datos) as render:
                        hoja = render[i]
                        texto = ocr(hoja.render(scale=min(2, 3000 / max(hoja.get_size()))).to_pil())
                lineas.append(texto)
        elif ext in (".png", ".jpg", ".jpeg"):
            with Image.open(buffer, formats=["PNG", "JPEG"]) as im:
                lineas.append(ocr(im))
        else:
            raise ValidationError("Use PDF, DOCX, JPG o PNG.")
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError("No se pudo extraer el texto. Compruebe el formato y que no esté protegido.") from exc
    texto = "\n".join(linea.strip() for linea in "\n".join(lineas).splitlines() if linea.strip()).replace("\x00", "")
    if not texto or len(texto) > 100000 or texto.count("\n") > 5000:
        raise ValidationError("Se necesita texto legible de hasta 100 000 caracteres y 5 000 líneas.")
    return texto
