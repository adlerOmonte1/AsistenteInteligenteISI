# Evaluaciones 29 y 30 · Tesis y suficiencia

Las dos corridas usaron las mismas 202 preguntas, las fichas publicadas y
embeddings locales. La 29 usó respuestas deterministas o extractivas. La 30
usó Qwen 2.5 de 1,5 mil millones de parámetros en Ollama, por localhost.
Ollama redactó 14 respuestas de la evaluación completa y no hubo fallos
de conexión durante la corrida final. No se usaron proveedores externos.

| Indicador | Eval. 25 local | Eval. 29 sin Ollama | Eval. 30 con Ollama |
|---|---:|---:|---:|
| Intención correcta | 74,8 % | 75,2 % | 75,2 % |
| Ficha correcta | 77,2 % | 77,2 % | 77,2 % |
| Dato clave | 150/202 (74,3 %) | 150/202 (74,3 %) | 146/202 (72,3 %) |
| Alertas del validador | 0 | 0 | 0 |

La 29 recuperó la intención de TES_Q31 y TES_Q39. TES_Q53 ahora pregunta
por el trámite cuando se consulta el correo sin contexto y pierde la
etiqueta esperada en el primer turno. Después de aclarar que es tesis,
recupera la ficha y el dato. Ollama perdió el acierto automático de dato
clave en TES_Q03, TES_Q04, TES_Q19 y TES_Q54 frente a la 29. Estos fallos
automáticos pueden incluir cambios de redacción.

## Hasta el segundo turno

Se usaron 35 casos de tesis y suficiencia que requerían aclaración en la
referencia o que ahora la solicitan para evitar mezclar modalidades. En
cada caso se respondió con la modalidad y, cuando se sabía, con la etapa.
Se exigió la ficha esperada, el dato clave y que las citas pertenecieran
solo a la modalidad correspondiente.

| Versión | Casos que cumplen los tres criterios |
|---|---:|
| Código anterior de main, con las mismas métricas globales de la 25 | 20/35 |
| Evaluación 29, sin Ollama | 32/35 |
| Evaluación 30, con Ollama | 32/35 |

La mejora en este conjunto fue de 12 casos. TES_Q50 pregunta si las fotos
son para bachiller, tesis o suficiencia. Al confirmar tesis, usa TES_F09.
TES_Q24 devuelve la ficha correcta y el trámite en Login, aunque el
evaluador todavía no reconoce el dato clave completo. TSP_Q15 devuelve
la ficha de jurados del plan si el estudiante especifica la etapa,
pero su clave de referencia evalúa la pregunta aclaratoria. TES_Q60
todavía requiere indicar qué informe de tesis se consulta.

La evaluación 29 queda como mejor referencia y el servidor local usa
generación y embeddings locales sin Ollama. Se conservan las corridas
comparadas. Este cambio es local.
