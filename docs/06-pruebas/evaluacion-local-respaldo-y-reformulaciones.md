# Evaluación local de respaldo documental y reformulaciones

Se ejecutó la evaluación 17 con generación y embeddings locales. Se conservaron
los 202 casos originales y los criterios de la evaluación 15. La evaluación 15
sigue disponible en el panel local.

| Indicador | Evaluación 15 | Evaluación 17 | Cambio |
|---|---:|---:|---:|
| Intención correcta | 71,3 % | 71,3 % | 0,0 pp |
| Ficha correcta | 74,6 % | 75,1 % | +0,5 pp |
| Dato clave incluido | 71,8 % | 71,8 % | 0,0 pp |
| Alertas del validador | 0 | 0 | 0 |

Los 12 casos adicionales se ejecutaron por separado contra el código de
`711cb55` y el código actualizado, usando la misma base local y los mismos
criterios. La selección incluye casos usados para reproducir y corregir el
problema, por lo que sus resultados sirven como prueba de regresión.

| Casos nuevos | Antes | Después |
|---|---:|---:|
| Dato sin respaldo o fuera de alcance | 1/6 | 6/6 |
| Reformulación con ficha y dato esperado | 4/6 | 6/6 |
| Total | 5/12 | 12/12 |

Las preguntas sobre un recargo de prácticas, un descuento de tesis, un
reembolso de suficiencia y una multa por sílabos ya reciben un aviso de falta
de respaldo. También se comprobó que preguntar por el plazo de la constancia
de ingreso por traslado externo devuelve el plazo de esa constancia.

Los casos viven en `backend/apps/evaluacion/tests/casos_respaldo.json` y se
ejecutan con `python -m pytest apps/evaluacion/tests/test_respaldo.py` desde
`backend/`. La corrida con 202 preguntas permanece en el panel local como
evaluación 17. Las metas de intención, ficha y dato clave todavía están
pendientes. Cero alertas no certifica exactitud para consultas no ensayadas.
