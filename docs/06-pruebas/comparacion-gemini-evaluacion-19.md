# Evaluación 19 con Gemini · correcciones de tesis y convalidación

Se repitieron las mismas 202 preguntas de las evaluaciones 17 y 18. La búsqueda
conservó los embeddings locales. Gemini completó 18 redacciones y el resto
se resolvió sin llamarlo. Los tres casos corregidos respondieron directamente
desde una ficha publicada y se comprobaron también desde el chat local.

| Indicador | 17 · local | 18 · Gemini | 19 · Gemini con correcciones |
|---|---:|---:|---:|
| Intención correcta | 71,3 % | 71,3 % | 72,8 % |
| Ficha correcta | 75,1 % | 75,1 % | 75,6 % |
| Dato clave | 145/202 (71,8 %) | 140/202 (69,3 %) | 143/202 (70,8 %) |
| Alertas del validador | 0 | 0 | 0 |

- **TES_Q08** usa únicamente TES_F01 y devuelve el nombre del trámite en Login
  y el correo institucional para enviar los requisitos de asesor técnico de tesis.
- **CPP_Q20** usa únicamente CPP_E01 y da el sistema UDH y el correo del
  expediente. Si la pregunta es ambigua, acota la respuesta a la convalidación
  de prácticas por experiencia laboral.
- **CPP_Q21** usa únicamente CPP_E01 para la convalidación. Indica el máximo
  de 20 días y conserva la incertidumbre sobre el inicio del cómputo y si son
  hábiles o calendario. Una consulta explícita por informe final de prácticas
  regulares sigue resolviéndose con PPP_E04.
- **CPP_Q08** también recuperó el acierto de dato clave frente a la 18 porque
  ahora usa directamente el plazo de CPP_E01.

La 19 ganó tres aciertos de dato clave frente a la 18 (CPP_Q08, CPP_Q21 y
TES_Q08). Frente a la 17, permanecen los dos fallos automáticos de TES_Q04 y
TES_Q54. Se conserva la **17 como mejor referencia de dato clave** y la **19
como la mejor corrida con Gemini**. Las tres quedan disponibles en la base
local. Producción continúa en modo local.
