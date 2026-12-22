# Asistente actual en las 50 notas difíciles: umbrales y errores por criterio

Ajuste y prueba de EST-01, y prueba de EST-02, con las respuestas de Jev guardadas y sin volver a consultarlo ([`scripts/curva_umbral.py`](../../scripts/curva_umbral.py)). Ninguna de estas notas es ya ciega: las tablas muestran el costo de cada umbral, pero no sirven para elegirlo. Las 30 oficiales no se incluyen porque salen de una plantilla y no distinguen umbrales.

## Después de la corrida: la fecha del examen no es su valor (post hoc, 21-12)

El lector de números tomaba el 18 de «HbA1c del 18 de noviembre de 2026: 8,4 %» como el valor (PRU-15) y dejaba «no candidato» a quien debía ir a revisión. Ahora ignora las fechas entre el término y su valor. Se probó con frases nuevas (`test_la_fecha_del_examen_no_es_su_valor`).

| Conjunto | Antes | Ahora |
|---|---|---|
| EST-01 oficial | 30/30 | 30/30 |
| EST-01 ajuste | 10/12 | 10/12 |
| EST-01 prueba | 24/28 | **25/28** |
| EST-02 prueba | 8/10 | 8/10 |

La corrección se hizo conociendo la nota que fallaba, así que la mejora no es una medición independiente.

## Errores por criterio, con los umbrales actuales

| Criterio | Esperado → obtenido | Veces | Causa |
|---|---|---|---|
| EST-01 embarazo | no_aplica o cumple → sin_info | 3 | La edad escrita como «41a» o como año de nacimiento no se lee, y el criterio depende de ella |
| EST-01 insulina, otro_estudio, renal | → sin_info | 3 | En AJU-02 y AJU-08 Jev responde «sin dato» (0,87 y 0,57). En PRU-21 acierta con 0,82, pero una respuesta que deja fuera a la persona necesita 0,90 |
| EST-02, seis criterios | → sin_info | 6 | E2P-07: el enmascarador tapó «AINE», la barrera bloqueó el envío y la nota quedó sin evaluar |
| EST-02 vfg | no_cumple → sin_info | 1 | Varias VFG con fecha en la nota (E2P-06) |
| EST-02 embarazo | no_aplica → sin_info | 1 | La edad abreviada (E2P-05) |

Los 14 errores quedan en «sin información», y las 7 notas con resultado equivocado van a revisión sin necesitarlo. Ninguna pierde un candidato ni convierte un «revisar» en otra cosa.

## Curva de umbrales

Un umbral más alto deja pasar solo las respuestas más seguras de Jev; el resto queda «sin información» y la nota va a revisión.

| Umbral (general / descarta) | Resultados correctos | Candidatos perdidos | «Revisar» → candidato | Revisiones evitables |
|---|---|---|---|---|
| 0,00 / 0,00 (sin umbral) | 42/50 | 0 | 1 | 6 |
| 0,50 / 0,50 | 42/50 | 0 | 1 | 6 |
| 0,60 / 0,60 | 43/50 | 0 | 0 | 6 |
| 0,70 / 0,70 | 42/50 | 0 | 0 | 7 |
| 0,80 / 0,80 | 43/50 | 0 | 0 | 7 |
| **0,80 / 0,90 (actual)** | **43/50** | **0** | **0** | **7** |
| 0,90 / 0,90 | 42/50 | 0 | 0 | 8 |
| 0,95 / 0,95 | 39/50 | 0 | 0 | 11 |

Bajo 0,60 aparece un «revisar» convertido en candidato: AJU-10, donde Jev da la HbA1c por cumplida con 0,55. Entre 0,60 y 0,90 la diferencia es de una nota, menos de lo que 50 notas permiten distinguir. Los umbrales se fijaron antes de la prueba y se mantienen: bajarlos a 0,60 dejaría un margen de solo 0,05 frente a ese error.
