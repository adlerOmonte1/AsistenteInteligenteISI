# Evaluación 20 local · comparación con 17 y 19

Las tres corridas usaron los mismos 202 casos y embeddings locales. La 19 usó
Gemini para la redacción. La 20 usó el proveedor local para generación y
embeddings con las correcciones de tesis y convalidación.

| Indicador | 17 · local | 19 · Gemini | 20 · local |
|---|---:|---:|---:|
| Intención correcta | 71,3 % | 72,8 % | 72,8 % |
| Ficha correcta | 75,1 % | 75,6 % | 75,6 % |
| Dato clave | 145/202 (71,8 %) | 143/202 (70,8 %) | 145/202 (71,8 %) |
| Alertas del validador | 0 | 0 | 0 |

Frente a la 17, se corrigió la intención de TES_Q08, CPP_Q20 y CPP_Q21,
además de la ficha de CPP_Q21. Frente a la 19, se recuperó el acierto del
dato clave de TES_Q04 y TES_Q54. Los demás indicadores por caso se
mantuvieron en ambas comparaciones.

La **evaluación 20** queda como referencia. Frente a la 17 mejora intención y
ficha y mantiene dato clave y alertas. Frente a la 19 mejora dato clave y
mantiene intención, ficha y alertas. Las tres evaluaciones se conservan en
el panel local.
