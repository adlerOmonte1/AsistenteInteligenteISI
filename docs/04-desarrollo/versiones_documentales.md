# Actualizar documentos del portal

## Operación

1. En el panel abre **Conocimiento → Actualizar documentos**. Selecciona un PDF, DOCX, JPG o PNG de hasta 10 MB. El análisis se realiza en el servidor del sistema. No subas expedientes con datos personales para publicarlos como normativa.
2. Confirma la coincidencia sugerida o elige la fuente correcta. Para una nueva serie indica el trámite y un título distinto. Si el nombre normalizado coincide con una serie existente, el sistema trabaja sobre esa serie.
3. Pulsa **Analizar y comparar**. Comprueba el texto extraído y los bloques anteriores y nuevos. Una columna vacía indica una inserción o eliminación. Verifica manualmente cifras, fechas, direcciones y el orden de los cuadros en los flujogramas.
4. Revisa las sugerencias. Se identifican líneas sustituidas literalmente, importes y campos explícitos de fases numeradas sin ambigüedad, o secciones precedidas por un código de ficha. Para otro formato usa **Añadir cambio**. Selecciona cada ficha afectada y edita la sección completa. Si se retiró un requisito, bórralo de la respuesta. Si la fuente ya no indica un dato obligatorio, escribe «No indicado». Quitar una propuesta conserva la respuesta anterior.
5. Escribe un motivo apto para publicación. Guarda como borrador o envía a revisión. La opción de actualizar solo el documento requiere confirmación. Para crear fichas que aún no existen usa **Proponer fichas nuevas** y el flujo de revisión de fichas.
6. Otra persona con rol revisor abre la propuesta en **Actualizar documentos**. Puede devolverla con observaciones o aprobarla. La aprobación guarda versiones de las fichas y actualiza el índice y la edición pública en una misma transacción. Si otra persona editó alguna ficha, se bloquea la aprobación. Devuelve la propuesta para que se prepare de nuevo.
7. Comprueba **Documentos y normativa** en el portal y prueba las preguntas que cambiaron en el chat. La captura del 16/12/2026 se conserva como archivo de referencia.
8. Para recuperar contenido, abre una publicación anterior y selecciona **Restaurar como borrador**. Verifica las modificaciones inversas de las respuestas y repite la revisión. La recuperación no borra las publicaciones intermedias.

## Ejemplo de Word con secciones explícitas

Cada línea del ejemplo corresponde a un párrafo de Word. Los valores son ilustrativos.

```text
BAC_P02
Pago: No indicado
Plazo: No indicado
```

## Instalación

### Aprendizaje supervisado

En **Conversaciones**, activa el filtro de consultas pendientes. Abre una consulta, redacta una pregunta general sin datos personales y selecciona la ficha y sección que la resuelven. Si falta información, aprueba primero la actualización documental. Desde **Aprendizaje supervisado**, otra persona con rol de revisor puede ver la respuesta, aprobarla, rechazarla o retirar la asociación. Las preguntas coincidentes tras normalización recuperan la sección vigente. Las paráfrasis siguen el clasificador habitual.

Para exportar la evaluación desde el directorio backend, ejecuta `python manage.py informe_calidad 3 informe.md --inicial 1` sustituyendo los números por los identificadores del panel. Se informa también el subconjunto sin coincidencias exactas con los ejemplos activos al generar el informe.

### Configuración del servidor

Ejecuta las migraciones de Django. La importación inicial completa con `python manage.py importar_conocimiento` registra las seis fuentes iniciales cuando existen los procesos y los archivos en docs. En una instalación que ya tiene fichas editadas, ejecuta únicamente `python manage.py shell -c "from apps.conocimiento.services.ediciones import inicializar; inicializar()"` para cargar las fuentes sin reimportar las fichas.

Los binarios y la auditoría de versiones se guardan en PostgreSQL. Incluye esta base en los respaldos. La extracción utiliza Tesseract para imágenes y páginas escaneadas sin capa de texto. Docker instala el idioma español. En Windows instala las dependencias de requirements y coloca spa.traineddata en la carpeta ocr del entorno virtual o configura TESSDATA_PREFIX con el directorio que contiene el idioma. Las cargas se limitan a 100 páginas de PDF, 100 000 caracteres y 5 000 líneas. Las propuestas y los borradores requieren autenticación. Solo se exponen públicamente las ediciones aprobadas de procesos visibles.
