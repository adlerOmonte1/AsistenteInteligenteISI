# Evaluación del asistente · ejecución 3

Se utilizó el proveedor local en ambas mediciones. Se conservaron las 202 preguntas. Las 13 preguntas de la carpeta alternativa de convalidación se asignaron a las fichas e intenciones equivalentes del proceso principal. La comparación refleja tanto esa corrección de etiquetas como los ajustes del chatbot. Se usaron los resultados para ajustar el sistema, por lo que esta evaluación mide regresión y requiere validación adicional con preguntas nuevas.

Los porcentajes se calculan solo cuando hay un valor esperado. Se cuenta como acierto de ficha si al menos una de las fichas citadas coincide. El indicador de clave admite coincidencia literal o cobertura del 70 % de palabras. Un fallo de clave requiere revisar tanto la respuesta como el criterio.

| Grupo | Casos | Intención (%) | Ficha (%) | Clave (%) | Alertas del validador |
|---|---:|---:|---:|---:|---:|
| Inicial · 1 | 202 | 63.4 | 48.2 | 25.7 | 0 |
| Resultado global | 202 | 68.3 | 73.6 | 39.6 | 0 |
| bachiller_conv_ppp | 39 | 82.1 | 82.1 | 66.7 | 0 |
| general | 6 | 83.3 | — | 0.0 | 0 |
| ppp | 48 | 93.8 | 79.2 | 52.1 | 0 |
| titulo_tesis | 61 | 44.3 | 59.0 | 27.9 | 0 |
| titulo_tsp | 18 | 44.4 | 66.7 | 22.2 | 0 |
| traslados | 30 | 70.0 | 88.9 | 26.7 | 0 |
| Sin coincidencia exacta con ejemplos activos | 138 | 55.8 | 68.7 | 34.8 | 0 |

La última fila excluye preguntas idénticas tras normalización. No garantiza independencia de paráfrasis. Cero alertas no certifica exactitud institucional. Las metas son 90 % en intención y ficha y 95 % en clave.

## Preguntas por revisar (136)

| Caso | Pregunta | Revisar | Ficha esperada | Fichas citadas |
|---|---|---|---|---|
| BAC_Q08 | dónde veo si las oficinas atendieron mis requisitos del bachiller | clave | BAC_P04 | BAC_P04 |
| BAC_Q11 | después del consejo de facultad a dónde pasa mi bachiller | ficha, clave | BAC_P06 | BAC_P05 |
| BAC_Q12 | cuánto cuesta el bachiller | clave | BAC_P01 | BAC_P01 |
| BAC_Q13 | puedo sacar el bachiller sin haber hecho prácticas | clave | BAC_P01 | BAC_P01 |
| BAC_Q14 | qué se hace en el paso 5 del bachiller | clave | BAC_P05 | BAC_P05 |
| CPP_Q01 | cuánto tiempo de trabajo necesito para convalidar mis prácticas | intención, ficha, clave | CPP_E00 | CPP_E01 |
| CPP_Q08 | cuántos días tengo para presentar el informe de convalidación | clave | CPP_E01 | CPP_E01 |
| CPP_Q14 | qué ciclo debo haber concluido para convalidar | intención | CPP_E00 | CPP_E00, PPP_E00 |
| CPP_Q15 | mi trabajo debe ser de mi carrera | intención, ficha, clave | CPP_E00 | TSP_F03, TES_F09 |
| CPP_Q17 | a quién dirijo la solicitud de convalidación | clave | CPP_E01 | TRA_I05, TRA_X05, CPP_E01 |
| CPP_Q18 | qué lleva la ficha de evaluación | ficha, clave | CPP_E01 | PPP_T02, TRA_X06, TRA_I06 |
| CPP_Q19 | a qué correo envío los requisitos | intención, ficha, clave | CPP_E01 | — |
| CPP_Q20 | dónde inicio el trámite de convalidación | intención, clave | CPP_E01 | CPP_E01, TRA_I05 |
| CPP_Q21 | cuántos días tengo para presentar el informe de ppp | intención, ficha | CPP_E01 | PPP_E04, PPP_E02, PPP_T01 |
| CPP_Q22 | qué hace la comisión de ppp | intención, ficha, clave | CPP_E03 | PPP_E00 |
| GEN_TES_Q01 | hola | clave | — | — |
| GEN_TES_Q02 | qué puedes hacer | clave | — | — |
| GEN_TES_Q03 | gracias | clave | — | — |
| GEN_TES_Q04 | chau | clave | — | — |
| GEN_TES_Q05 | quiero hablar con una persona | clave | — | — |
| GEN_TES_Q06 | cuánto cuesta la pensión | intención, clave | — | TES_F02 |
| PPP_Q02 | las prácticas son obligatorias o me puedo exonerar | clave | PPP_E00 | PPP_E00 |
| PPP_Q05 | puedo hacer prácticas en una empresa de marketing | ficha, clave | PPP_E00 | — |
| PPP_Q07 | estoy en séptimo ciclo, ya puedo empezar mis prácticas | clave | PPP_E00 | PPP_E00 |
| PPP_Q10 | no sé qué me toca hacer en mis prácticas | clave | PPP_E00 | PPP_E00 |
| PPP_Q13 | qué piden para el informe final de ppp | clave | PPP_E04 | PPP_E04 |
| PPP_Q14 | qué papeles piden para las prácticas | clave | PPP_E00 | PPP_E00 |
| PPP_Q15 | cómo saco la carta de presentación | clave | PPP_E01 | PPP_E01 |
| PPP_Q17 | qué hago durante las prácticas | clave | PPP_E03 | PPP_E03 |
| PPP_Q22 | a qué correo mando los documentos de la etapa 3 | ficha, clave | PPP_E03 | TSP_F06, BAC_P04, TRA_I04 |
| PPP_Q23 | a qué correo envío los documentos de prácticas | ficha, clave | PPP_E00 | — |
| PPP_Q25 | cuánto cuesta todo el proceso de prácticas | ficha, clave | PPP_E01 | — |
| PPP_Q26 | cuánto se paga por el plan de ppp | intención, ficha, clave | PPP_E02 | PPP_E00 |
| PPP_Q30 | plazos de las ppp | ficha, clave | PPP_E02 | — |
| PPP_Q31 | en cuánto tiempo sale la carta de presentación | clave | PPP_E01 | PPP_E01 |
| PPP_Q32 | qué es el anexo 04 | clave | PPP_T02 | PPP_T02 |
| PPP_Q36 | dónde descargo los anexos de ppp | clave | PPP_T02 | PPP_T02 |
| PPP_Q38 | cada cuánto me reúno con mi supervisor | ficha, clave | PPP_E03 | PPP_E02 |
| PPP_Q40 | la sustentación es virtual o presencial | clave | PPP_E04 | PPP_E04 |
| PPP_Q41 | cuántas faltas puedo tener en las prácticas | ficha | PPP_T01 | PPP_E03, PPP_E00 |
| PPP_Q44 | no me llega la carta de presentación | clave | PPP_E01 | PPP_E01 |
| PPP_Q45 | cómo sé si ya aprobaron mi plan | clave | PPP_E02 | PPP_E02 |
| PPP_Q46 | ya aprobé mis prácticas, qué sigue | clave | PPP_E04 | PPP_E04 |
| PPP_Q47 | trabajo hace 2 años en sistemas, igual tengo que hacer prácticas | intención, ficha, clave | PPP_E00 | TSP_F03, TSP_F00, PPP_E03 |
| PPP_Q48 | qué es el anexo 09 | intención, ficha, clave | PPP_T02 | CPP_E01 |
| TES_Q02 | qué necesito para designar asesor | clave | TES_F01 | TES_F01, TSP_F01 |
| TES_Q03 | cómo saco la constancia del curso de conducta responsable | intención | TES_F01 | TSP_F01, TES_F00, TES_F01 |
| TES_Q04 | mi tesis es en pareja, qué más presento | intención | TES_F01 | TES_F01 |
| TES_Q05 | cuánto tiempo tengo en la fase 1 | intención, ficha, clave | TES_F01 | PPP_T02, PPP_E02, PPP_E01 |
| TES_Q06 | cuánto dura mi asesor | clave | TES_F01 | TES_F01, TSP_F01 |
| TES_Q07 | cuánto cuesta designar asesor | intención, ficha, clave | TES_F01 | TSP_F01, TSP_F02 |
| TES_Q08 | qué trámite genero en Login para asesor | intención, clave | TES_F01 | TES_F01, TSP_F01, TSP_F03 |
| TES_Q09 | qué es el doc objetante | intención, clave | TES_F02 | TES_F02 |
| TES_Q10 | requisitos para designar objetante | clave | TES_F02 | TES_F02 |
| TES_Q11 | cuánto cuesta la designación de objetante | clave | TES_F02 | TES_F02 |
| TES_Q12 | cuánto tiempo tengo para subsanar observaciones del jurado objetante | intención, ficha, clave | TES_F02 | PPP_T01, PPP_E04, PPP_E02 |
| TES_Q13 | qué trámite hago para objetante | intención | TES_F02 | TES_F02 |
| TES_Q14 | ya tengo objetante, qué sigue | intención, ficha, clave | TES_F03 | TES_F02 |
| TES_Q15 | qué necesito para aprobar mi proyecto de tesis | intención, ficha, clave | TES_F03 | TES_F02 |
| TES_Q16 | cuánto demora la fase 3 | intención, ficha, clave | TES_F03 | TES_F02 |
| TES_Q17 | quién emite la constancia de originalidad | intención, ficha, clave | TES_F03 | TRA_X02, TSP_F03, TRA_I02 |
| TES_Q18 | cuánto se paga en aprobación del trabajo | intención, clave | TES_F03 | TSP_F03, TES_F03 |
| TES_Q19 | cómo pido jurados revisores | intención | TES_F04 | TES_F04 |
| TES_Q20 | requisitos fase 4 | intención, ficha, clave | TES_F04 | TSP_F02, TSP_F00, TSP_F01, TSP_F05 |
| TES_Q21 | cuántos días tiene la fase 4 | intención, ficha | TES_F04 | TES_F05, TES_F09 |
| TES_Q23 | cuánto cuesta jurados revisores | clave | TES_F04 | TES_F04 |
| TES_Q24 | ya tengo jurados, ahora qué | ficha, clave | TES_F05 | TSP_F02, TSP_F04 |
| TES_Q25 | requisitos aprobación informe final | intención, ficha, clave | TES_F05 | TES_F06, TES_F08, TSP_F07 |
| TES_Q26 | cuántos días tengo para subsanar el informe final | ficha, clave | TES_F04 | PPP_E04, TSP_F04, TES_F06 |
| TES_Q27 | cuál es el plazo propio de aprobación de la fase 5 | intención | TES_F05 | TES_F05 |
| TES_Q28 | cuánto cuesta aprobar el informe final | intención, ficha, clave | TES_F05 | — |
| TES_Q29 | qué necesito para la pre sustentación | intención, clave | TES_F06 | TES_F06 |
| TES_Q30 | cuánto cuesta la pre sustentación | clave | TES_F06 | TES_F06 |
| TES_Q31 | mi informe quedó observado en pre sustentación | intención, clave | TES_F06 | TES_F06 |
| TES_Q32 | a dónde envío el informe de conformidad del asesor | clave | TES_F04 | TES_F04, TES_F02 |
| TES_Q33 | quiénes son los tres jurados | intención, ficha, clave | TES_F06 | TSP_F02, TES_F04 |
| TES_Q34 | qué trámite hago para pre sustentar | intención | TES_F06 | TES_F06 |
| TES_Q35 | ya pre sustenté, qué sigue | ficha, clave | TES_F07 | TES_F06, PPP_E00 |
| TES_Q37 | de qué es la boleta de pago de la fase 7 | clave | TES_F07 | TES_F07 |
| TES_Q38 | necesito ser bachiller para declarar apto | intención, clave | TES_F07 | TES_F07, TSP_F06 |
| TES_Q39 | qué aprobación de presustentación necesito para declarar apto | intención, clave | TES_F07 | TES_F07, TSP_F06 |
| TES_Q40 | cuánto tiempo tengo en la fase 7 | intención, ficha, clave | TES_F07 | PPP_T02, PPP_E03, PPP_E02 |
| TES_Q41 | ya declaré apto, y ahora | clave | TES_F08 | TES_F08 |
| TES_Q42 | qué necesito para fecha y hora | clave | TES_F08 | TES_F08 |
| TES_Q43 | cuántos días tengo para pedir fecha de sustentación | clave | TES_F08 | TES_F08, TES_F06, TES_F07 |
| TES_Q44 | cuánto cuesta el trámite de fecha y hora | clave | TES_F08 | TES_F08 |
| TES_Q47 | qué es la constancia del repositorio | intención, ficha | TES_F09 | TSP_F08 |
| TES_Q48 | qué envío al repositorio | intención, clave | TES_F09 | TES_F09, TRA_I07, BAC_P03 |
| TES_Q49 | cuándo es el Consejo de Facultad | clave | TES_F09 | TES_F09 |
| TES_Q50 | qué fotos piden | intención, ficha, clave | TES_F09 | BAC_P02 |
| TES_Q51 | cuándo me entregan el grado | intención, ficha, clave | TES_F09 | BAC_P06, CPP_E01 |
| TES_Q52 | a qué número consulto en fase 9 | intención, ficha, clave | TES_F09 | TES_F00 |
| TES_Q53 | a qué correo envío los requisitos | ficha, clave | TES_F00 | — |
| TES_Q55 | tesis o TSP | ficha, clave | TES_F00 | TES_F09, TES_F03 |
| TES_Q57 | dónde queda la facultad | ficha, clave | TES_F00 | — |
| TES_Q59 | quién atiende mi trámite, oficio o resolución | intención | TES_F00 | TSP_F03, BAC_P06, TES_F00 |
| TES_Q60 | el informe | intención, ficha, clave | TES_F00 | TES_F08, TES_F06, TSP_F05 |
| TES_Q61 | cuántas fases tiene la titulación por tesis en total | intención, ficha, clave | TES_F00 | TES_F09, TES_F03 |
| TSP_Q02 | qué requisitos necesito para solicitar asesor en la fase 1 | clave | TSP_F01 | BAC_P01, TSP_F01, TES_F01 |
| TSP_Q03 | qué presento para la designación de jurados de la fase 2 | intención, clave | TSP_F02 | TSP_F02, TES_F04, TSP_F04 |
| TSP_Q04 | cuánto dura como máximo la evaluación de la fase 2 | ficha, clave | TSP_F02 | TSP_F04, TSP_F03 |
| TSP_Q05 | q necesito para aprobar el trabajo en la fase 3 | intención, clave | TSP_F03 | TSP_F03, TES_F03 |
| TSP_Q07 | qué llevo para los jurados del informe final de la fase 4 | clave | TSP_F04 | TSP_F04, TES_F04 |
| TSP_Q08 | me observaron en la fase 4 cuánto tiempo tengo para subsanar | intención, ficha, clave | TSP_F04 | PPP_E01, PPP_E02, PPP_E03 |
| TSP_Q09 | qué documentos exige aprobar el informe final en fase 5 | intención, clave | TSP_F05 | TSP_F05, TES_F05, TES_F06, TSP_F04 |
| TSP_Q10 | cuanto cuesta el apto para sustentación de la fase 6 | intención, ficha, clave | TSP_F06 | TES_F07 |
| TSP_Q11 | qué documentos y formato del informe debo presentar en fase 6 | ficha, clave | TSP_F06 | PPP_E04, TSP_F05 |
| TSP_Q13 | qué necesito para optar mi título en la fase 8 | intención, clave | TSP_F08 | TSP_F08, TES_F09 |
| TSP_Q14 | cómo sigo el trámite y la entrega de mi título profesional TSP | intención, ficha, clave | TSP_F08 | TES_F09 |
| TSP_Q15 | cómo tramito la designación de mis jurados | clave | TSP_F02 o TSP_F04 | TSP_F02, TSP_F04 |
| TSP_Q16 | desde cuándo cuentan los dos años para TSP | intención, ficha, clave | TSP_F00 | TES_F01, TES_F04, TES_F06 |
| TSP_Q17 | cómo organizo mis evidencias laborales para TSP | intención, clave | TSP_F00 | TSP_F00, TSP_F03 |
| TSP_Q18 | qué presento con órdenes de servicio para TSP | intención | TSP_F00 | TSP_F00, TSP_F03 |
| TRA_Q01 | cuánto cuesta sacar mi certificado para traslado interno | clave | TRA_I01 | TRA_I01 |
| TRA_Q03 | para interno cuánto demora la constancia de ingreso | clave | TRA_I02 | TRA_I02 |
| TRA_Q05 | dónde dejo mis requisitos del traslado interno | intención, clave | TRA_I04 | TRA_I04 |
| TRA_Q07 | qué comparan para convalidar mis cursos en traslado interno | clave | TRA_I06 | TRA_I06 |
| TRA_Q09 | ya terminó la evaluación de la fase seis interna qué sigue | ficha, clave | TRA_I07 | TRA_I05, TRA_X06, TRA_X07 |
| TRA_Q11 | cuanto vale cada silabo para traslado interno | clave | TRA_I03 | TRA_I03 |
| TRA_Q12 | para mi traslado interno cuánto demora | clave | — | TES_F02 |
| TRA_Q13 | es gratis la constancia de ingreso para traslado interno | intención, clave | TRA_I02 | TRA_I02 |
| TRA_Q14 | puedes mirar cómo va mi solicitud de traslado interno | clave | TRA_I05 | TRA_X05, TRA_X01, TRA_I05 |
| TRA_Q15 | mi ruta de Login para interno en qué cambia frente al externo | ficha, clave | TRA_I05 o TRA_X05 | — |
| TRA_Q16 | cuánto sale el certificado de estudios para traslado externo | intención | TRA_X01 | TRA_X01 |
| TRA_Q18 | quién emite la constancia de ingreso para externo | clave | TRA_X02 | TRA_X02 |
| TRA_Q19 | precio de un sílabo para traslado externo | clave | TRA_X03 | TRA_X03 |
| TRA_Q20 | a qué oficina llevo los documentos de traslado externo | intención, clave | TRA_X04 | TRA_X04 |
| TRA_Q21 | según el documento qué opción elijo para registrar externo | clave | TRA_X05 | TRA_X06, BAC_P01, TRA_X05 |
| TRA_Q22 | cuántos días demora la evaluación de Coordinación para externo | intención, clave | TRA_X06 | TRA_I06, TRA_X06 |
| TRA_Q23 | quién manda la resolución de convalidación externa y a dónde | clave | TRA_X06 | TRA_X06 |
| TRA_Q24 | salgo de UDH a otra universidad ya recibí la resolución externa qué sigue según el documento | intención, clave | TRA_X07 | TRA_X06, TRA_X07 |
| TRA_Q25 | en traslado externo la universidad de destino reconoce todos mis cursos automáticamente | ficha, clave | TRA_X07 | — |
| TRA_Q27 | en externo la constancia de ingreso sale el mismo día | intención, clave | TRA_X02 | TRA_X02 |
| TRA_Q28 | mi solicitud externa está observada puedes ver qué falta | intención, clave | TRA_X05 | TRA_X05, TRA_X06 |
| TRA_Q29 | para externo esos cinco soles de qué son | intención, clave | — | TRA_X05, TRA_X07 |
| TRA_Q30 | quiero que me guíes paso a paso con mi traslado externo | clave | — | TRA_X05, TRA_X06 |
