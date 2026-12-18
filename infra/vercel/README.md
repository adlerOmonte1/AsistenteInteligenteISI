# Despliegue en Vercel

La raíz que se publica se prepara con los archivos de este directorio. Incluye
`apps/`, `comun/`, `config/` y `manage.py` de `backend/`. Copie
`backend/requirements/base.txt` como `requirements.txt` en esa raíz.

Compile el portal con `npm run build:portal` y copie `frontend/dist/portal/browser/`
a `public/`. Compile el panel con `npm run build:admin -- --base-href /panel/`
y copie `frontend/dist/admin/browser/` a `public/panel/`. Arme el directorio
`public/` desde una carpeta limpia para evitar arrastrar recursos antiguos.

Para el OCR, descomprima `4.0.0_best_int/spa.traineddata.gz` del paquete
`@tesseract.js-data/spa@1.0.0` como `ocr/spa.traineddata`. El paquete desplegado
usa el SHA-256 `0062377729b81cc268b1822f09eb1c08c09f3f7f1c6b422540b51555a7eeea70`
del archivo descomprimido.

Configure `DATABASE_URL` para Neon con pgvector y `DJANGO_SECRET_KEY` en Vercel.
Aplique las migraciones de Django a la base antes de desplegar una versión nueva.
Conserve las credenciales en las variables del entorno.
