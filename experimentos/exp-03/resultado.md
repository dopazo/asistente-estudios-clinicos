# exp-03: ¿qué campos falla el borrador automático? Resultado

Una corrida por estudio, el 19-12-2026, con MedGemma 2 4B en Ollama: [`corridas/medgemma2_e4b-20261219-143618`](corridas/medgemma2_e4b-20261219-143618). Hipótesis en [hipotesis.md](hipotesis.md), en el commit `fa28826`, antes de correr.

## Respuesta

El borrador acierta casi todos los campos (el 94 % en EST-01 y el 92 % en EST-02). Aun así, aprobado sin revisión **rompe el asistente**: con el borrador de EST-01, las reglas aciertan 14 de las 30 notas oficiales en vez de 30. La causa es un solo error de vocabulario: la edad se busca con la palabra «Edad», no con «años». Sin la edad, casi todos los pacientes pasan a «revisar». No se pierde ningún candidato, pero el médico recibe 16 revisiones que no hacían falta.

Por eso el borrador lo aprueba una persona. La validación ya lo avisaba: el ejemplo «paciente de 58 años» daba `sin_info` y quedó en `pendientes`, así que `cargar_estudio` se niega a usar el borrador.

## Tabla

| Estudio | Criterios sin fallas | Campos correctos | Sobrantes | CIE-10 igual | Fecha | Pendientes | Segundos |
|---|---|---|---|---|---|---|---|
| EST-01 | 4/7 | 73/77 (94,8 %) | 0 | no: falta E10 | sí | 3 | 34 |
| EST-02 | 5/7 | 71/77 (92,2 %) | 0 | sí | sí | 5 | 36 |

**Efecto en pacientes (EST-01, solo reglas, 30 notas oficiales):**

| Archivo | Resultados correctos | Criterios correctos | Candidatos perdidos | Revisiones evitables |
|---|---|---|---|---|
| A mano | 30/30 | 210/210 | 0 | 0 |
| Borrador sin revisar | 14/30 | 158/210 | 0 | 16 |

## Errores del borrador

| Estudio | Criterio | Qué hizo el modelo | Efecto |
|---|---|---|---|
| Ambos | edad | Término «Edad» en vez de «años», unidad «años» y, además, un `aplica_si` con edad máxima 75 (u 80) dentro del propio criterio de edad | La regla no encuentra la edad: la edad y el embarazo (que depende de ella) quedan sin dato |
| EST-01 | diagnóstico | Agregó `minimo: 12` además de `minimo_meses: 12` | Ninguno visible: la clase `antiguedad` no usa `minimo` |
| EST-01 | otro estudio | Leyó «en los últimos 6 meses» como antigüedad mínima (`minimo_meses: 6`) en vez de ventana | La regla ya no limita el plazo: un estudio de hace años contaría como actual |
| EST-01 | CIE-10 | Solo E11 (el texto menciona E11); el archivo a mano agrega E10 | Ninguno en la decisión |
| EST-02 | expectativa de vida | Clase `rango_numerico` con máximo 1 «años», en vez de `abierto` | Con reglas no se puede leer; con Jev, la pregunta queda con un rango que no corresponde |

**Cobertura de términos:** 0,22 en EST-01 y 0,38 en EST-02, en promedio. El borrador trae pocos sinónimos (sin «DM2», «TFG» ni marcas de insulina).

## Predicciones

| Predicción | Resultado |
|---|---|
| 7 criterios por estudio, sin sobrantes, fecha bien | ✅ |
| Del 80 % al 95 % de los campos | ✅ 94,8 % y 92,2 % |
| Fallas en `aplica_si` del embarazo, en `incluye_limites` de «menor de 30», en la clase de la expectativa de vida y en `numero_antes` | 1 de 4: falló la clase de la expectativa de vida (salió `rango_numerico`, no `presencia`). El embarazo, el límite renal y `numero_antes` salieron bien. No se previó el error de la edad ni el de la ventana de 6 meses |
| Cobertura de términos entre 0,3 y 0,7 | EST-02 sí (0,38); EST-01 no (0,22) |
| Al menos 1 pendiente por estudio | ✅ 3 y 5 |
| S2 pierde al menos un resultado con el borrador | ✅ 16 de 30 |
| Menos de 2 minutos por estudio | ✅ 34 y 36 s |

## Qué no se hizo

- No se ajustó el prompt después de ver los borradores. Agregar al ejemplo un criterio de edad probablemente corregiría el error principal, pero sería post hoc.
- No se probó otro modelo generativo. Un modelo más grande o un servicio externo podría acertar más; el texto de criterios no trae datos de pacientes, así que enviarlo afuera no tiene problema de privacidad.
- Ningún borrador se aprobó.
