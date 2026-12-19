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
