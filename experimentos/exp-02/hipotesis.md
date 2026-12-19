# exp-02: ¿S3 evita errores peligrosos de S2, y cuántas revisiones cuesta? Hipótesis

Escrita el 19-12-2026, antes de correr. Nadie de este lado ha leído las notas de prueba: las escribió una sesión aparte, sin ver el código, y las revisaron 4 revisores independientes que solo informaron dudas sobre las etiquetas. Esta corrida cubre la parte de EST-01; la de EST-02 llega en la fase 6.

## Diseño

- **Datos:** las 28 notas de `datos_dificiles/prueba/` (PRU-01 a PRU-28), **una sola corrida**.
- **Sistemas:**
  - **S1:** palabras clave.
  - **S2:** reglas.
  - **S3:** el asistente con reglas, Jev `jev-1.16.0` con el prompt v3 y la fusión del 19-12.
  - **Modelo solo:** sin reglas y sin umbral; sirve para medir la calibración.
- **Sistema congelado:** se fija en el commit que agrega esta hipótesis. El corredor se niega a usar `prueba/` si hay cambios sin commit y guarda el commit en `config.json`.
- **Qué no entra:** dos mejoras pendientes quedan fuera de esta medición:
  - Poner en la pregunta las equivalencias del archivo del estudio.
  - Dejar en `sin_info` un criterio cuya evidencia es `other`.
- **Corredor probado en ajuste** (`corridas/ajuste-20261219-004655`): reproduce la corrida `jev-v3` de exp-01, con 10/12 resultados y 82/84 criterios.

## Reglas fijadas antes de correr

1. **Privacidad previa:** antes de enviar una nota a Jev, se enmascara y se comprueba que no quede ningún valor de `prueba/datos_personales.csv`. Solo se muestran conteos, nunca texto. Si queda alguno, esa nota no sale del equipo: S3 la evalúa con solo reglas y se informa como falla de CA3. El enmascarador no se corrige a mitad de la corrida.
2. **Fallas del servicio:** cada nota se reintenta 3 veces. Si sigue fallando, se evalúa con solo reglas (`reglas_respaldo`, como en `procesar`) y se informa cuántas notas quedaron así.
3. **Sin correcciones y nueva corrida:** lo que se corrija después de ver la prueba es *post hoc* y se marca así. Esas notas dejan de ser ciegas.
4. **Etiquetas dudosas:** si al analizar un error la etiqueta parece equivocada, no se corrige en silencio. Se informan las dos cuentas, con la etiqueta original y con la corregida.
5. **Análisis de errores:** las notas se leen recién después de la corrida, solo para explicar los errores.
6. **Calibración:** el ECE se calcula con el modelo solo, como en exp-01.

## Qué cuenta como «el modelo vale la pena»

**Errores peligrosos** = candidatos perdidos + «revisar» convertidos en candidato. El modelo vale la pena si se cumplen las tres condiciones:

1. S3 no tiene más errores peligrosos que S2.
2. S3 tiene menos revisiones evitables que S2.
3. S3 acierta al menos 4 resultados más que S2 de 28. Con 28 notas, una diferencia de 1 o 2 no se distingue del azar.

Si S3 tiene **más** errores peligrosos que S2, el modelo no vale la pena así como está, aunque acierte más. En ese caso, el asistente debería operar con solo reglas o con umbrales más estrictos, y eso se informa.

## Predicciones (en número de notas, de 28)

| Métrica | S1 | S2 | S3 |
|---|---|---|---|
| Candidatos perdidos | 2 o más | 0 o 1 | 0 |
| «Revisar» → candidato | 0 a 2 | 0 | 0 o 1 |
| Resultados correctos | 9 a 15 | 7 a 13 | 16 a 22 |
| Revisiones evitables | — | 10 o más | la mitad de S2 o menos |

- **Criterios correctos:** S2 entre el 70 % y el 82 % y S3 entre el 86 % y el 94 %, de 196.
- **El resultado de S3 baja respecto de ajuste** (83 %, inflado), porque las correcciones v3 se diseñaron con esas notas. Se espera entre el 57 % y el 79 %.
- **Modelo solo:** al menos un error peligroso. Por eso va siempre junto con las reglas.
- **Calibración:** ECE del modelo solo menor que 0,05, frente a 0,005 en ajuste con v3.
- **Operación:** menos de 2 s por nota y unos USD 0,0002 por nota.
- **CA2, CA3 y CA6:** 0 fallas y ninguna nota con fuga. Las notas con sexo 3, 93 o 99 dejan en `sin_info` los criterios que dependen del sexo.
- **Citas:** en los criterios acertados, al menos el 90 % de las citas de S3 apunta a la evidencia etiquetada (cubre la mitad de sus palabras o más).
- **Dónde fallará S3:** sobre todo en `otra_persona` y `fechas`. Son las categorías donde la pregunta de evidencia puede elegir una oración que menciona el término pero habla de otra persona o de otro momento.
