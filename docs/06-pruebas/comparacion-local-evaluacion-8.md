# Comparación local con la evaluación 8

Se usaron las mismas 202 preguntas y se evaluó la primera respuesta. Tanto el generador como los embeddings fueron locales. La prueba se ejecutó en una transacción que se revirtió al terminar. Los criterios TES_Q14, TES_Q17 y TES_Q55 se actualizaron para evaluar el contenido esperado.

| Grupo | Versión | Intención (%) | Ficha (%) | Clave (%) | Alertas |
|---|---|---:|---:|---:|---:|
| Todos | Evaluación 8 | 67.3 | 67.9 | 62.9 | 0 |
| Todos | Cambios verificados | 68.8 | 69.9 | 65.3 | 0 |
| titulo_tesis | Evaluación 8 | 37.7 | 47.5 | 45.9 | 0 |
| titulo_tesis | Cambios verificados | 42.6 | 54.1 | 54.1 | 0 |
| titulo_tsp | Evaluación 8 | 38.9 | 44.4 | 38.9 | 0 |
| titulo_tsp | Cambios verificados | 38.9 | 44.4 | 38.9 | 0 |
| traslados | Evaluación 8 | 90.0 | 92.6 | 76.7 | 0 |
| traslados | Cambios verificados | 90.0 | 92.6 | 76.7 | 0 |
| ppp | Evaluación 8 | 89.6 | 79.2 | 79.2 | 0 |
| ppp | Cambios verificados | 89.6 | 79.2 | 79.2 | 0 |
| bachiller_conv_ppp | Evaluación 8 | 79.5 | 79.5 | 79.5 | 0 |
| bachiller_conv_ppp | Cambios verificados | 79.5 | 79.5 | 79.5 | 0 |
| general | Evaluación 8 | 83.3 | — | 0.0 | 0 |
| general | Cambios verificados | 83.3 | — | 0.0 | 0 |

## Casos de tesis que cambiaron

| Caso | Vía anterior → actual | Intención | Ficha | Clave |
|---|---|---|---|---|
| TES_Q06 | aclaracion → determinista | No → Sí | No → Sí | No → Sí |
| TES_Q14 | determinista → determinista | Sí → Sí | Sí → Sí | No → Sí |
| TES_Q17 | aclaracion → determinista | No → Sí | No → Sí | No → Sí |
| TES_Q55 | aclaracion → determinista | No → Sí | No → Sí | No → Sí |
| TES_Q57 | aclaracion → determinista | Sí → Sí | No → Sí | No → Sí |
