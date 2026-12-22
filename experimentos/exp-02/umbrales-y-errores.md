# Asistente actual en las 50 notas difíciles: umbrales y errores por criterio

Ajuste y prueba de EST-01, y prueba de EST-02, con las respuestas de Jev guardadas y sin volver a consultarlo ([`scripts/curva_umbral.py`](../../scripts/curva_umbral.py)). Ninguna de estas notas es ya ciega: las tablas muestran el costo de cada umbral, pero no sirven para elegirlo. Las 30 oficiales no se incluyen porque salen de una plantilla y no distinguen umbrales.

## Después de la corrida: la fecha del examen no es su valor (post hoc, 21-12)

El lector de números tomaba el 18 de «HbA1c del 18 de noviembre de 2026: 8,4 %» como el valor (PRU-15) y dejaba «no candidato» a quien debía ir a revisión. Ahora ignora las fechas entre el término y su valor. Se probó con frases nuevas (`test_la_fecha_del_examen_no_es_su_valor`).

| Conjunto | Antes | Con la corrección |
|---|---|---|
| EST-01 oficial | 30/30 | 30/30 |
| EST-01 ajuste | 10/12 | 10/12 |
| EST-01 prueba | 24/28 | **25/28** |
| EST-02 prueba | 8/10 | 8/10 |

La corrección se hizo conociendo la nota que fallaba, así que la mejora no es una medición independiente.

## Errores por criterio, con el asistente actual (22-12, después de [exp-04](../exp-04/resultado.md))

| Criterio | Esperado → obtenido | Veces | Causa |
|---|---|---|---|
| Embarazo (ambos estudios) | no_aplica → no_cumple | 3 | El código no lee la edad y vale la respuesta de Jev, «no». El resultado de la nota no cambia: en los dos casos no hay exclusión |
| EST-01 otro_estudio | cumple → sin_info | 1 | PRU-21: Jev acierta, pero no llega al 0,90 que exige descartar. Otro criterio ya deja la nota en «no candidato» |
| EST-02 expectativa_vida | no_cumple → sin_info | 1 | E2P-04: «pronóstico favorable» con 0,77. **La nota va a revisión** |
| EST-02 vfg | no_cumple → sin_info | 1 | E2P-06: varias mediciones con fecha. **La nota va a revisión** |
| EST-02 vfg | cumple → sin_info | 1 | E2P-05: la frase elegida tiene 0,61. Otro criterio ya deja la nota en «no candidato» |
| EST-02 diálisis o trasplante | sin_info → no_cumple | 1 | E2P-07: la nota descarta la diálisis, pero no menciona el trasplante. Jev lo da por respondido con 0,92. La nota es «no candidato» por otro criterio |

Son 8 errores en 350 criterios, y solo dos cambian el resultado de una nota. El último es el más delicado: en otra nota podría dar por resuelto un dato que falta.

## Curva de umbrales

Un umbral más alto deja pasar solo las respuestas más seguras de Jev; el resto queda «sin información» y la nota va a revisión.

| Umbral (general / descarta) | Resultados correctos | Candidatos descartados por error | «Revisar» → candidato | Revisiones evitables |
|---|---|---|---|---|
| 0,00 / 0,00 (sin umbral) | 48/50 | 0 | 1 | 0 |
| 0,50 / 0,50 | 48/50 | 0 | 1 | 0 |
| 0,60 / 0,60 | 48/50 | 0 | 0 | 1 |
| 0,70 / 0,70 | 48/50 | 0 | 0 | 1 |
| 0,80 / 0,80 | 48/50 | 0 | 0 | 2 |
| **0,80 / 0,90 (actual)** | **48/50** | **0** | **0** | **2** |
| 0,90 / 0,90 | 48/50 | 0 | 0 | 2 |
| 0,95 / 0,95 | 44/50 | 0 | 0 | 6 |

Entre 0,60 y 0,90 el total de aciertos no cambia, así que estas notas no permiten elegir un umbral mejor. Bajo 0,60 aparece un aviso de candidato a quien le falta un dato. Los umbrales se fijaron antes de la evaluación y se mantienen.
