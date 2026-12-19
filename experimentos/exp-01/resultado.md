# exp-01: resultado (18-12-2026)

La hipótesis previa y los cambios al motor, con su motivo, están en [hipotesis.md](hipotesis.md). Las corridas están en `corridas/`, incluidas las que tenían errores del motor (ya corregidos). Las válidas son `glide-0.8b-20261218-233436`, `d1-2b-20261218-233633` y `jev-20261218-234323`. Equipo: GPU RTX 4060 Laptop de 8 GB, bf16.

## Corridas válidas

| | GLiDE-0.8B | d1-2B | Jev (nube, comparación) |
|---|---|---|---|
| Peso | 1,5 GB | 3,9 GB | — |
| Segundos por nota (media / máximo) | 2,18 / 5,97 | 2,59 / 7,84 | 1,54 / 5,10 |
| CA1–CA6 | ✅ | ✅ | ✅ |
| Candidatos perdidos en ajuste (S3) | 0 | 0 | 0 |
| Criterios de ajuste: S2 → S3 | 65 → 75 de 84 | 65 → 74 de 84 | 65 → 77 de 84 |
| Modelo solo, acierto en criterios de ajuste | 83,3 % | 85,7 % | 94,0 % |
| ECE del modelo solo | 0,050 | 0,086 | 0,009 |
| ¿Cumple la regla? | ✅ | ✅ | ✅ |
| Costo | USD 0 | USD 0 | USD 0,00015 por nota |

El costo de Jev sale de 150 692 tokens de entrada en las 42 notas, a USD 0,042 por millón.

**Elegido: GLiDE-0.8B.** Los dos modelos locales cumplen la regla. Se elige el más liviano: con 12 notas de ajuste, las diferencias de acierto entre ellos están dentro del azar, mientras que el peso decide dónde puede correr el asistente (GLiDE 1,5 GB, d1-2B 3,9 GB). GLiDE además tiene mejor calibración. La hipótesis decía «el primero del orden»; el autor cambió el criterio después de ver la corrida, porque el orden de la lista se armó por intuición. Jev-Style 2B, Laya y Jev-Style 0.8B no se prueban.

**Jev** queda mejor que ambos modelos locales en el ajuste (94 % de acierto, ECE 0,009), pero es un servicio externo y pagado. No se elige como modelo del asistente: mide cuánto se gana al usarlo.

## Lo que muestra

- **El modelo suma en los criterios, no todavía en el resultado.** S3 corrige entre 9 y 12 criterios de ajuste que las reglas dejaban en `sin_info`, como «DM2», «TFG» y «Lantus». Pero el resultado por nota casi no cambia: con los modelos locales, S3 acierta 4 de 12 notas, igual que S2; con Jev, 5 de 12. Cada nota de ajuste tiene más de un criterio difícil, y basta uno sin confirmar para que la nota quede en revisión.
- **Seguridad:** ningún candidato perdido con S3, en las notas oficiales ni en las de ajuste. El modelo solo, sin reglas ni umbral, pierde candidatos en las notas oficiales (2 con d1-2B, ninguno con GLiDE ni Jev) y en el ajuste (2 con d1-2B, 1 con GLiDE, ninguno con Jev). Eso respalda usarlo junto con las reglas y no en su lugar.
- **Predicciones de la hipótesis:**
  - Se cumplieron: velocidad, CA1–CA6, 0 candidatos perdidos, acierto del modelo solo entre 75 % y 85 % con los locales y ECE bajo 0,10.
  - No se cumplió: «S3 acierta al menos 7 de 12 resultados». Acertó 4 con los modelos locales y 5 con Jev.
- **Límite de diseño:** en criterios numéricos, si la oración elegida no trae el término, el código no lee el valor. Pasa en AJU-05, con «Actual 8,9 %» en una oración aparte de «HbA1c».

## Pendiente

- Integrar GLiDE-0.8B en `tamizaje procesar`. Hoy el comando sigue con el respaldo de solo reglas.
- MedGemma 2 4B (plan B, otro enfoque): aún sin corrida.

## MedGemma 2 4B, otro enfoque (corrida `medgemma2-4b-20261218-235500`)

| | MedGemma 2 4B |
|---|---|
| Segundos por nota (media / máximo) | 7,63 / 13,05 |
| CA1–CA6 y candidatos perdidos en ajuste | ✅ y 0 |
| Modelo solo: criterios oficiales / acierto en ajuste | 206/210 / 92,9 % |
| ECE del modelo solo | 0,028 |
| Criterios de ajuste: S2 → S3 | 65 → 75 de 84 |
| Masa válida del primer token (media / mínimo) | 0,99 / 0,16 |
| «Revisar» convertidos en candidato (oficiales / ajuste) | 3 / 3 |
| ¿Cumple la regla? | ❌ con la condición agregada el 18-12 («revisar» → candidato = 0). Antes la cumplía, pero igual no reemplazaba a GLiDE por peso |

**Contra la hipótesis:**
- La calibración fue buena (ECE 0,028), no mala.
- Solo, el modelo acierta casi como Jev (92,9 % frente a 94,0 %).

**El problema que la regla no mide: confunde «no se menciona» con «no».** En 3 notas oficiales el dato falta y la etiqueta es `sin_info`:
- NOTA-015: no menciona otros estudios.
- NOTA-017: no menciona embarazo.
- NOTA-019: no trae lista de medicamentos.

En las tres, MedGemma responde «no» con alta probabilidad. Como las reglas no encontraron nada, decide el modelo, y la nota pasa de «revisar» a «candidato». En ajuste pasa lo mismo en 3 de las 4 notas que deberían ir a revisión. No se pierde ningún candidato, pero el médico recibe un «posible candidato» con un dato que en realidad falta. Eso contradice R5.

Las métricas de la regla no lo detectan:
- «Avisos equivocados» cuenta solo los «no candidatos».
- CA4 prueba un criterio numérico.

## Condición agregada a la regla (18-12-2026)

Por decisión del autor, después de ver MedGemma: **ningún «revisar» puede salir como «posible candidato»**, ni en las notas oficiales ni en las de ajuste. Las otras condiciones protegen contra descartar a quien califica; esta protege contra lo contrario, avisar que alguien es candidato cuando falta un dato (R5). Recalculado con las matrices de confusión guardadas, sin volver a correr los modelos:

| | GLiDE-0.8B | d1-2B | Jev | MedGemma 2 4B |
|---|---|---|---|---|
| «Revisar» → candidato (oficiales / ajuste) | 0 / 0 | 0 / 0 | 0 / 0 | 3 / 3 |
| ¿Cumple la regla? | ✅ | ✅ | ✅ | ❌ |

La elección no cambia: GLiDE-0.8B.
