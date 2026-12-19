# exp-01: ¿qué modelo de decisión usa el asistente? Hipótesis

Escrita el 18-12-2026, antes de la primera corrida completa. Solo se habían probado 3 notas oficiales (NOTA-028, NOTA-003 y NOTA-025) para comprobar que el modelo carga.

## Diseño

- **Modelos**, en el orden de la sección 5 de la spec: d1-2B, GLiDE-0.8B, Jev-Style 2B, Laya y Jev-Style 0.8B. Se usa el primero que cumpla la regla. Gemini Decision 2 entra como comparación. MedGemma 2 4B es el plan B si ninguno cumple.
- **Preguntas por criterio:**
  - «¿qué oración contiene la información?», con opciones `O01`…`Onn` y `other`.
  - Solo en `presencia` y `abierto`, además: «¿qué dice la nota?», con opciones `si`, `no` y `sin_dato`.
  - El modelo recibe solo las oraciones enmascaradas.
- **Datos:** 30 notas oficiales etiquetadas y 12 de ajuste. No se usan las notas de prueba.
- **Sistemas:** S2 son las reglas, S3 el asistente con reglas y modelo, y «modelo solo» es el modelo sin reglas y sin umbral.
- **Regla de elección:**
  - Tarda 30 s o menos por nota.
  - Cumple CA1–CA6.
  - No pierde candidatos en ajuste.
  - El modelo solo acierta al menos el 80 % de los criterios de ajuste.
- **Equipo:** GPU RTX 4060 Laptop de 8 GB con bf16, y PyTorch sin flash attention (se usa SDPA). También se informa el tiempo en CPU.

## Predicciones para d1-2B

1. **Velocidad:** unos 2 s por nota en GPU y unos 30 s en CPU, medido en una nota. En GPU cumple con holgura; en CPU, justo en el límite.
2. **CA1–CA6 en las notas oficiales:** se cumplen. Las reglas firmes deciden casi todo y el modelo no cambia una lectura firme.
3. **Ajuste, con S3:**
   - 0 candidatos perdidos.
   - S3 acierta más resultados que S2, que hoy acierta 4 de 12, porque el modelo confirma sinónimos como «DM2», «A1c», «TFG» y «Lantus».
   - Se esperan al menos 7 resultados correctos de 12.
4. **Modelo solo en ajuste:** acierta entre el 75 % y el 85 % de los criterios, así que puede quedar bajo el 80 %. El riesgo principal es la pregunta de evidencia en criterios numéricos de exclusión. En la prueba de carga, para NOTA-028 eligió `other` en el criterio renal aunque la nota trae la VFG, quizá porque la VFG no era grave.
5. **Calibración:** el ECE del modelo solo es menor que 0,10. d1-2B informa 0,012 en el Decision Index, pero en otros datos e idioma.

## Qué haría cambiar el plan

- Si no cumple la regla, se pasa al siguiente modelo del orden. No se ajustan las preguntas para que este modelo pase.
- Cambiar la redacción de las preguntas sería un experimento aparte, que la spec dejó fuera.

## Cambio después de la primera corrida (18-12-2026)

La primera corrida completa de d1-2B (`corridas/d1-2b-20261218-232129`) perdió un candidato en ajuste (AJU-03). La causa estaba en el motor, no en el modelo:

1. La fusión aceptaba el acuerdo entre una regla dudosa y el modelo sin mirar la probabilidad. En AJU-03 el modelo dijo «usa insulina» con solo 0,58 y descartó a un candidato. Ahora el acuerdo también exige el umbral.
2. En los criterios numéricos, el estado del modelo lo leía el mismo lector de reglas en la oración elegida, aunque esa lectura fuera dudosa. Así, el acuerdo no era independiente (AJU-06). Ahora una lectura dudosa no se confirma.

Los dos cambios valen para todos los modelos y no tocan las preguntas. Las predicciones de arriba no cambian. La corrida anterior queda guardada.

## Segundo cambio (18-12-2026, después de la corrida de GLiDE-0.8B)

Con d1-2B y GLiDE-0.8B el asistente quedó idéntico a las reglas. La causa era el primer cambio: para confirmar una lectura numérica se exigía que fuera «firme», y una lectura hallada por sinónimo («DM2», «TFG») nunca lo es. El modelo no podía confirmar lo que le corresponde. Ahora la lectura guarda por separado si se encontró por sinónimo y si es dudosa. El modelo confirma sinónimos, pero no lecturas dudosas. Se repiten ambas corridas. Las corridas con el error quedan guardadas.

## MedGemma 2 4B como otro enfoque (hipótesis previa, 18-12-2026)

Pedido por el autor después de ver los resultados de GLiDE, d1-2B y Jev. Escrita antes de la corrida completa: solo se probaron NOTA-028 y NOTA-003 para ajustar el formato. Gemma 4 razona antes de responder y su primer token no era una letra; se desactivó el razonamiento con `think: false`.

- **Método:** una llamada por pregunta, con las opciones etiquetadas con letras. Se pide un token con temperatura 0 y la probabilidad sale de los `top_logprobs` del primer token, renormalizados entre las letras válidas. En la prueba, más del 98 % de la probabilidad cayó en letras válidas.
- **Predicciones:**
  1. Velocidad: entre 7 y 11 s por nota. Cumple el límite de 30 s.
  2. Calibración mala: ECE mayor que 0,10. Casi todas sus respuestas tienen probabilidad cercana a 1, así que los umbrales de 0,80 y 0,90 no filtran sus errores.
  3. Con «DM2», «TFG» y «Lantus», el modelo solo acierta más criterios de ajuste que GLiDE (83 %), por su vocabulario clínico.
  4. Por esa mala calibración, el riesgo de perder candidatos con S3 es mayor que con GLiDE.
- **Aunque cumpla la regla, no reemplaza a GLiDE:** pesa 6,6 GB y se elige el más liviano.

## Prompt v2 con Jev (hipótesis previa, 19-12-2026)

Pedido por el autor tras ver que la ventaja de Jev casi no llega al resultado. Reabre en forma acotada el experimento de redacción de preguntas que la spec había dejado fuera: una sola versión nueva, comparada con la actual, y solo con Jev.

- **Qué cambia en v2** (todo sale del archivo del estudio; nada específico de EST-01 en el código):
  1. La fecha de referencia y los plazos ya calculados, por ejemplo «cuenta solo si terminó después del 16-06-2026».
  2. La pregunta de evidencia nombra los términos y sinónimos y dice que pueden venir abreviados.
  3. «Sin dato» se describe como la opción cuando la nota no lo menciona.
- **Predicciones:**
  1. AJU-07 («hasta agosto de este año») pasa de 0,66 a una probabilidad de al menos 0,90 en «sí», y el criterio se resuelve.
  2. AJU-03 y AJU-04 no cambian: los frena la fusión (desacuerdo con una regla dudosa), no la pregunta.
  3. Sin candidatos perdidos y sin «revisar» convertidos en candidato.
  4. El asistente acierta como máximo un resultado de ajuste más (6 de 12).
- **Riesgo:** con 12 notas de ajuste, una mejora de uno o dos criterios no se distingue del azar. Solo las notas de prueba dirán si generaliza.

## Tres correcciones y prompt v3 con Jev (hipótesis previa, 19-12-2026)

Aprobadas por el autor después de revisar los 6 errores de ajuste de Jev v2. Las tres se encontraron mirando las notas de ajuste, así que **el resultado en ajuste quedará inflado**. Solo las notas de prueba miden si generalizan.

1. **Fusión:** si la regla es dudosa y el modelo da otro estado concreto sobre el umbral de ese estado, gana el modelo. Es un cambio del motor y vale para cualquier modelo.
2. **Criterios numéricos (prompt v3):** también se pregunta «¿se cumple?», con los límites y la convención del valor más reciente en el texto. La respuesta se usa solo cuando el código no puede leer el valor. Los equivalentes del archivo se agregan a los términos de búsqueda.
3. **«Sin dato» (prompt v3):** se quita «lo dice de otra persona», que hacía que Jev ignorara la lista de medicamentos del paciente.

**Predicciones:**
- Se recuperan AJU-03 y AJU-04 (corrección 1), AJU-08 (corrección 3) y al menos 2 de AJU-02, AJU-05 y AJU-06 (corrección 2). El resultado en ajuste sube a entre 10 y 12 de 12.
- Siguen en 0 los candidatos perdidos y los «revisar» convertidos en candidato.
- Las notas oficiales siguen en 210/210.
- Riesgo: con la corrección 1, un modelo seguro y equivocado podría descartar a alguien. Con Jev, en estas notas, no se espera.

## GLiDE-0.8B con v3 y la nueva fusión (hipótesis previa, 19-12-2026)

Mismo sistema que Jev v3, para ver cuánto de la mejora llega al modelo local.

**Predicciones:**
- Mejora menos que Jev: entre 6 y 8 de 12 resultados en ajuste. Sus respuestas tienen menos confianza (ECE 0,050 y probabilidades más repartidas), así que pocas superan los umbrales de 0,80 y 0,90.
- Riesgo: con la nueva fusión, una respuesta segura y equivocada podría descartar a alguien. Se espera 0, pero es el modelo con más candidatos perdidos cuando se usa solo (1 en v1).
