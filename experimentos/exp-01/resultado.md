# exp-01: resultado (18-12-2026)

> **Decisión vigente (19-12-2026): el asistente usa Jev** (ver «Decisión final», al final). Las secciones intermedias son el historial de las corridas, en orden; donde dicen «Elegido: GLiDE-0.8B», era la elección del 18-12, después reemplazada.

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

## Prompt v2 con Jev (corrida `jev-v2-20261219-002037`, 19-12-2026)

| Notas de ajuste, asistente completo | Jev v1 | Jev v2 |
|---|---|---|
| Criterios correctos | 77/84 | **78/84** |
| Resultados correctos | 5/12 | **6/12** |
| Avisos equivocados | 4 | 3 |
| Revisiones evitables | 7 | 6 |
| Candidatos perdidos / «revisar» → candidato | 0 / 0 | 0 / 0 |
| ECE del modelo solo | 0,009 | 0,005 |
| Costo por nota | USD 0,00015 | USD 0,00018 (el prompt es más largo) |

**Predicciones:** se cumplieron las cuatro.
- AJU-07 («hasta agosto de este año») pasó de 0,66 a 0,91 en «sí». Ahora supera el umbral de 0,90, y la nota pasa de «revisar» a «no candidato», que es lo correcto.
- AJU-03 y AJU-04 no cambian: Jev responde bien con 0,98 y 0,99, pero la fusión los manda a revisión por el desacuerdo con una regla dudosa.

**Efecto lateral:** el modelo solo dejó de acertar el diagnóstico de NOTA-014, que dice «diabetes mellitus tipo 1». La pregunta v2 nombra solo los términos de «tipo 2», y el modelo ya no eligió esa oración. Dentro del asistente no cambia nada, porque la regla lo resuelve con un equivalente firme. Aun así, conviene incluir también los `equivalentes` del archivo en la pregunta.

**Lectura:** la mejora es de 1 criterio y 1 nota, en la dirección prevista y por la razón prevista: el modelo no conocía la fecha. Con 12 notas no se distingue del azar. El prompt v2 es más correcto en su diseño, pero el resultado no lo demuestra.

## ¿La regla de fusión ayudó?

Análisis con `scripts/analizar_fusion.py` sobre las respuestas guardadas de v1. Se miran los criterios donde las reglas no son firmes, en las 42 notas.

- **Cuando la regla dudosa y el modelo coinciden sobre el umbral** (10 casos con GLiDE, 11 con Jev), ambos aciertan siempre.
- **Cuando no coinciden** (6 casos con GLiDE, 5 con Jev), la regla dudosa estaba equivocada en 5 de 6 y en 5 de 5.
  - Haberle creído a la regla habría perdido un candidato con GLiDE: AJU-03.
  - Mandar esos casos a revisión le costó a Jev 2 aciertos, AJU-03 y AJU-04, que tenían probabilidad de 1,0.
- **Conclusión:** la fusión evita errores reales. Dejar que el modelo gane un desacuerdo cuando supera el umbral recuperaría esos 2 aciertos de Jev sin errores nuevos en estas notas, pero son solo 2 casos.

## Tres correcciones y prompt v3 con Jev (corrida `jev-v3-20261219-002739`, 19-12-2026)

| Notas de ajuste, asistente completo | Jev v1 | Jev v2 | Jev v3 + fusión |
|---|---|---|---|
| Resultados correctos | 5/12 | 6/12 | **10/12** |
| Criterios correctos | 77/84 | 78/84 | **82/84** |
| Avisos equivocados | 4 | 3 | 1 |
| Revisiones evitables | 7 | 6 | 2 |
| Candidatos perdidos / «revisar» → candidato | 0 / 0 | 0 / 0 | 0 / 0 |
| Costo por nota | USD 0,00015 | USD 0,00018 | USD 0,00022 |

Las notas oficiales siguen en 210/210, y el modelo solo también. ECE 0,005. 1,2 s por nota.

**Predicciones:**
- Se recuperaron AJU-03 y AJU-04 (fusión), y AJU-05 y AJU-06 (estado en criterios numéricos).
- No se recuperaron dos notas:
  - **AJU-02** («ERC et. 4, sin VFG reciente»): Jev responde «sin dato» con 0,85. Es razonable: el criterio está definido por la VFG, y que la ERC etapa 4 equivale a una VFG menor de 30 lo sabe el archivo del estudio (`equivalentes`), no la pregunta. Una mejora general sería poner en la pregunta las equivalencias del archivo.
  - **AJU-08** («madre usuaria de insulina» y lista sin insulina): Jev duda, con 0,54 en «sin dato» y 0,46 en «no».
- Resultado: 10 de 12, dentro del rango previsto.

**Cautela:** las tres correcciones se encontraron mirando estas 12 notas, así que este 10 de 12 está inflado. Lo que sí muestra es que los mecanismos funcionan como se diseñaron y que no agregaron errores peligrosos. La medición honesta será la de las 28 notas de prueba, con el sistema congelado.

## GLiDE-0.8B con v3 y la nueva fusión (corrida `glide-0.8b-v3-20261219-003051`, 19-12-2026)

| Notas de ajuste, asistente completo | GLiDE v1 | GLiDE v3 + fusión | Jev v3 + fusión |
|---|---|---|---|
| Resultados correctos | 4/12 | 5/12 | 10/12 |
| Criterios correctos | 75/84 | 76/84 | 82/84 |
| Avisos equivocados | 4 | 4 | 1 |
| Candidatos perdidos / «revisar» → candidato | 0 / 0 | 0 / 0 | 0 / 0 |
| Segundos por nota | 2,2 | 3,1 | 1,2 |

**Predicción:** GLiDE mejoró menos de lo previsto. Fueron 5 de 12, no entre 6 y 8. Recuperó AJU-05, porque ganó el desacuerdo con 0,96. Pero en el resto sus respuestas correctas se quedan bajo los umbrales:
- AJU-04: 0,46.
- AJU-07: 0,66.
- AJU-03, AJU-08 y AJU-01: responde «sin dato» con 0,86 a 0,93, donde Jev respondía bien.

**Un error nuevo, del tipo que la regla todavía no mide:** en AJU-06 (HbA1c 8,8 % en marzo y 7,1 % en noviembre), GLiDE respondió «sí, en rango», y la nota, que es «no candidato», salió como «posible candidato». No es un candidato perdido ni un «revisar» convertido en candidato. Es un aviso equivocado más, con un criterio mal confirmado. La pregunta de estado en criterios numéricos depende de que el modelo aplique la convención del valor más reciente, y GLiDE no lo hizo.

**Lectura:** la nueva fusión y v3 sirven sobre todo a un modelo seguro y bien calibrado, como Jev. Con GLiDE la mejora es de una nota y aparece un aviso equivocado. La brecha entre el modelo local y el de la nube creció: con v1 era de 1 nota (4 frente a 5); con v3 es de 5 notas (5 frente a 10).

## Decisión final (19-12-2026)

El autor elige **Jev** (`jev-1.16.0`, en la nube) como modelo de decisión del asistente, porque funciona mejor. Esto reemplaza la elección de GLiDE-0.8B del 18-12 (que se basó en el peso, con modelos que parecían parejos en acierto).

| Notas de ajuste, asistente completo (v3 + fusión nueva) | Jev | GLiDE-0.8B |
|---|---|---|
| Resultados correctos | **10/12** | 5/12 |
| Criterios correctos | **82/84** | 76/84 |
| Candidatos perdidos / «revisar» → candidato | 0 / 0 | 0 / 0 |
| Notas oficiales | 210/210 | 210/210 |
| Segundos por nota | 1,2 | 3,1 |
| Costo por nota | USD 0,00022 | USD 0 |

- **Por qué:** la brecha con el modelo local creció de 1 nota (prompt v1) a 5 notas (v3). Con la fusión nueva, el modelo de la nube aprovecha sus respuestas seguras (ECE 0,005); GLiDE deja las suyas bajo el umbral.
- **Costo:** unos USD 0,00022 por nota, por token de entrada; la salida es gratis. Ya no hay «sin costo por uso».
- **Condición de privacidad:** a Jev solo llega texto enmascarado, y la solicitud se bloquea si se detecta un dato personal. Con pacientes reales haría falta un contrato y la aprobación del responsable de privacidad.
- **Respaldo:** sin clave, sin conexión, con error del servicio o tras 60 s, la nota se evalúa con solo reglas (`reglas_respaldo`).
- **GLiDE-0.8B como alternativa local:** sin costo y sin enviar nada afuera, con peor resultado (5/12). Sirve a quien deba funcionar sin servicios pagados.
- **Cautela:** las correcciones se hallaron mirando las 12 notas de ajuste, así que estas cifras están infladas. La medición principal será con las 28 notas de prueba, aún no ejecutada.
- **Pendiente anterior:** «Integrar GLiDE-0.8B en `tamizaje procesar`» queda sin efecto; se integró Jev.

## MedGemma 2 4B con las preguntas v3 (corrida `medgemma2-4b-v3-20261222-003359`, 22-12-2026)

La primera corrida usó las preguntas v1. Como el error de MedGemma podía venir de ellas, se repitió con las v3 ([hipótesis previa](hipotesis-medgemma-v3.md)). Los dos modelos responden solos, sin reglas ni mínimo de probabilidad:

| 42 notas (30 del desafío y 12 de ajuste) | MedGemma v1 | MedGemma v3 | Jev v3 |
|---|---|---|---|
| Aciertos | 32 | 34 | **39** |
| Criterios de ajuste correctos | 78/84 | 79/84 | **81/84** |
| Candidatos descartados por error | 1 | 1 | **0** |
| «Revisar» → candidato | 6 | 5 | **1** |

**Se cumple la predicción: mejora, pero no llega a 0.** Parte del problema sí era la pregunta: NOTA-015 y NOTA-019 pasan a «sin dato». Lo que queda no se explica por ella:

- **Valores que cambian en el tiempo o se contradicen:** en AJU-06 la HbA1c era 8,8 % en marzo y 7,1 % en noviembre. La pregunta pide la más reciente, y respondió «cumple» con 0,999. En AJU-10 hay dos valores y no se sabe cuál vale; respondió «cumple» con 0,977.
- **Plazos:** en NOTA-052 el estudio terminó en enero de 2025, fuera de los 6 meses. Lo contó como participación reciente (0,82) y descartó a una candidata.
- **Datos que faltan:** NOTA-017 y AJU-11 siguen en «no» para embarazo, con más de 0,99.

**Por qué importa:** varios errores tienen una probabilidad mayor que el mínimo de 0,80 o 0,90, así que mandar a revisión las respuestas inseguras no los detiene.

**Límites de la comparación:** las preguntas v3 se ajustaron con Jev, lo que lo favorece. A MedGemma se le pidió una sola letra, sin razonar antes; con razonamiento podría responder mejor. El tiempo de esta corrida (16 s por nota) no es comparable, porque el equipo ejecutaba otras tareas.
