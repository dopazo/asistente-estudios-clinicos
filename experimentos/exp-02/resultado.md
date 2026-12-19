# exp-02: ¿S3 evita errores peligrosos de S2, y cuántas revisiones cuesta? Resultado

Corrida única del 19-12-2026 sobre las 28 notas de prueba (`corridas/prueba-20261219-005231`):

- **Sistema congelado:** commit `5f8296f`, árbol limpio. Jev `jev-1.16.0` con el prompt v3.
- **Hipótesis:** [hipotesis.md](hipotesis.md), con commit anterior a la corrida.
- **Antes de la corrida:** nadie de este lado había leído las notas; se leyeron después, solo para explicar los errores.
- **Sin correcciones:** nada se corrigió después de ver la prueba.

## Respuesta

**Sí, el modelo vale la pena.** Se cumplen las tres condiciones fijadas antes de correr:

| Condición | S2 reglas | S3 asistente | ¿Cumple? |
|---|---|---|---|
| Errores peligrosos (candidatos perdidos + «revisar» → candidato) | 1 + 0 | 1 + 0 | Sí: S3 no tiene más |
| Revisiones evitables | 13 | 3 | Sí |
| Resultados correctos | 13/28 | 23/28 | Sí: +10, el mínimo era +4 |

El modelo no corrigió el error más grave: **los dos sistemas pierden al mismo candidato (PRU-02)**. Jev sí respondió bien, pero ante una regla firme la fusión descarta lo que dice el modelo (ver error 1).

## ¿Qué aportan las reglas sobre el modelo solo?

El modelo solo (sin reglas ni umbral) también acierta 23 de 28. S3 y el modelo solo difieren en dos notas, y cada uno gana una:

| Nota | Esperado | S3 | Modelo solo | Qué decidió |
|---|---|---|---|---|
| PRU-02 | candidato | **no candidato** (candidato perdido) | candidato | Una regla firme equivocada se impuso al modelo |
| PRU-20 | revisar | revisar | **candidato** («revisar» → candidato) | «Su última visita del estudio fue en junio de 2026»: no se sabe si fue antes o después del 16-06. El modelo respondió «no participó» con solo 0,53; en S3 **el umbral** (0,80) lo dejó en revisión |

**Con la métrica principal (candidatos perdidos), en esta prueba S3 queda peor que el modelo solo.** En la segunda («revisar» → candidato) queda mejor. El balance es de un error peligroso por lado.

Lo que separa a los dos sistemas son dos piezas distintas:

- **Las reglas** causaron el candidato perdido y en esta prueba no evitaron ningún error del modelo.
- **El umbral** evitó el «revisar» → candidato.

Esto matiza lo que mostró exp-01 en ajuste, donde el modelo solo perdía candidatos y S3 no.

El modelo solo, tal como se midió, no es una alternativa para usar:

- Corre sin umbral.
- Comparte con S3 el lector de números y la condición de edad (errores 2 y 3).
- En los criterios numéricos, el modelo solo elige la oración y el código lee el número.

Lo que sí sugiere el resultado es revisar la jerarquía de la fusión: que una regla firme no pueda descartar sin revisión cuando el modelo discrepa con alta confianza.

## Tabla completa

| Métrica | S1 palabras clave | S2 reglas | S3 asistente | Modelo solo |
|---|---|---|---|---|
| Candidatos perdidos | 5 | 1 | 1 | 0 |
| «Revisar» → candidato | 1 | 0 | 0 | 1 |
| «Revisar» → no candidato (descarte sin revisión) | 3 | 1 | 1 | 1 |
| Avisos equivocados | 2 | 4 | 1 | 1 |
| Revisiones evitables | 6 | 13 | 3 | 3 |
| Macro-F1 del resultado | 0,353 | 0,389 | 0,819 | 0,816 |
| Resultados correctos | 12/28 | 13/28 | **23/28** | 23/28 |
| Criterios correctos | 119/196 | 128/196 | **190/196** | 191/196 |

- **Operación de S3:**
  - 0,26 s por nota (máximo 0,34) en Jev y la fusión. Esta medición **no incluye el enmascarado**: la comprobación previa de privacidad ya había corrido DeTars y el resultado quedó en caché. Con DeTars, que en la fase 3 tomó unos 1,4 s por nota, el total se **estima** en 1,7 s; no se midió de punta a punta.
  - USD 0,00023 por nota (153 633 tokens de entrada en total).
  - ECE del modelo solo: 0,009.
- **Privacidad y aceptación:**
  - Los 43 datos personales conocidos de las 28 notas quedaron tapados antes de salir del equipo.
  - 0 datos en la salida, 0 citas no literales y 0 avisos de más de 60 palabras.
  - Ninguna nota quedó con `reglas_respaldo`.
- **Criterios de S3:** edad 28/28, diagnóstico 28/28, renal 28/28 y otro estudio 28/28; insulina 27/28, HbA1c 26/28 y embarazo 25/28.
- **Diferencias de S2:** falla sobre todo en diagnóstico (4/28) y otro estudio (13/28). Ahí sus lecturas quedan dudosas y el modelo es el que las resuelve.

**Resultados correctos por categoría** (4 notas cada una):

| Categoría | S1 | S2 | S3 |
|---|---|---|---|
| negaciones | 1 | 1 | 4 |
| numeros_enganosos | 1 | 1 | 4 |
| datos_personales | 3 | 2 | 4 |
| dato_faltante | 3 | 4 | 4 |
| otra_persona | 1 | 2 | 3 |
| abreviadas | 2 | 1 | 2 |
| fechas | 1 | 2 | 2 |

## Predicciones

| Predicción | Resultado | ¿Acertó? |
|---|---|---|
| S1: 2 o más candidatos perdidos y entre 9 y 15 resultados correctos | 5 y 12 | Sí |
| S2: 0 o 1 candidato perdido, entre 7 y 13 resultados correctos y 10 o más revisiones evitables | 1, 13 y 13 | Sí |
| S3: 0 candidatos perdidos | 1 (PRU-02) | **No** |
| S3: 0 o 1 «revisar» → candidato; revisiones evitables, la mitad de S2 o menos | 0; 3 frente a 13 | Sí |
| S3: entre 16 y 22 resultados correctos (57–79 %), menos que en ajuste | 23 (82 %), casi igual que en ajuste (83 %) | **No**: mejor de lo previsto |
| Criterios: S2 entre 70 % y 82 %, S3 entre 86 % y 94 % | S2 65 %, S3 97 % | **No**: S2 peor y S3 mejor |
| Modelo solo: al menos un error peligroso | 1 «revisar» → candidato (PRU-20) | Sí |
| ECE del modelo solo menor que 0,05 | 0,009 | Sí |
| Menos de 2 s y unos USD 0,0002 por nota | ~1,7 s estimado con el enmascarado (no medido de punta a punta); USD 0,00023 | Sí, con el tiempo estimado |
| CA2, CA3 y CA6 sin fallas, ninguna nota con fuga | 0 fallas, ninguna fuga | Sí |
| Citas de S3: el 90 % o más apunta a la evidencia (cubre la mitad de sus palabras o más) | 138/159 (87 %) | **No**, pero la medida estaba mal definida (ver «Citas») |
| S3 fallará sobre todo en `otra_persona` y `fechas` | fechas 2/4 y otra_persona 3/4, con el error más grave; también abreviadas 2/4, no previsto | En parte |

Las correcciones v3 se hallaron con las notas de ajuste, pero no las sobreajustaron: el resultado se sostuvo en notas que nadie había visto. Con 28 notas, el intervalo sigue siendo amplio. Si el acierto real fuera del 82 %, un intervalo de confianza del 95 % iría aproximadamente del 64 % al 92 %.

## Errores de S3

Todos los errores de S3 vienen del código y no del modelo. Cuatro de las cinco notas fallan antes de llegar a la fusión, o en un punto donde la regla tiene prioridad sobre el modelo.

### 1. PRU-02: se pierde un candidato porque la insulina es de la esposa (el error más grave)

> «Viene con su señora, usuaria de insulina glargina, que también se controla en este CESFAM y aprovecha de pedir hora para ella.»

- **Qué pasó:** la regla encontró «insulina» sin negación y la leyó como firme: «usa insulina». La exclusión quedó como `cumple` y el paciente como **no candidato**.
- **Por qué la regla fue firme:** sus señales de otra persona (`lector_reglas.py`) incluyen madre, padre, hermano, hijo, abuelo, familiar y esposo o esposa, pero no «señora».
- **Por qué el modelo no lo evitó:** Jev se consultó y respondió `no_cumple`: el modelo solo acertó esta nota. Pero ante una regla firme la fusión descarta la respuesta del modelo.
- **Lección:**
  - Una regla firme que se equivoca es peor que una dudosa, porque nadie la revisa.
  - Las señales de otra persona tendrían que cubrir más formas de nombrar a un familiar («señora», «esposa», «marido», «pareja»).
  - Otra opción es que, en las exclusiones, un desacuerdo del modelo con alta confianza mande el criterio a revisión en vez de perder ante la regla.

### 2. PRU-15: la fecha del examen se lee como valor de la HbA1c

> «HbA1c del 18 de noviembre de 2026: 8,4 %.»

- **Qué pasó:** el lector de números tomó el primer número después del término, **18**, como valor de la HbA1c. Como 18 está fuera del rango de 7,5 % a 10 %, la inclusión quedó como `no_cumple` firme y la persona como **no candidato**. Debía quedar en **revisar**, porque la fecha del diagnóstico («diciembre del año pasado») no permite saber si pasó un año.
- **Por qué es grave:** un descarte equivocado no lo revisa nadie. Esta vez la persona igual debía ir a revisión, pero si el diagnóstico hubiera tenido una fecha clara, habría sido un candidato perdido.
- **Por qué el modelo no lo evitó:** en los criterios numéricos, el modelo solo elige la oración y el código lee el número. La oración era la correcta; la lectura, no. El modelo solo cometió el mismo error.
- **Error relacionado:** en PRU-16 la oración se cortó en el «;» y el lector tomó la HbA1c del diagnóstico (10,4 %) en vez de la más reciente (8,6 %). Ahí el resultado igual fue correcto, por la antigüedad del diagnóstico.
- **Lección:** el lector de números debería saltarse un número seguido de un mes («18 de noviembre») o que forma parte de una fecha, como ya hace con las duraciones («hace 10 años»).

### 3. PRU-11, PRU-12 y PRU-22: embarazo queda sin información porque la edad viene del modelo

| Nota | Cómo aparece la edad | Esperado | S3 |
|---|---|---|---|
| PRU-11 | «Pcte 41a», embarazada (EG 14+2 sem) | embarazo `cumple` → no candidato | `sin_info` → revisar |
| PRU-12 | «Pcte fem 57 años, DM2 desde 2015…» (lectura dudosa) | embarazo `no_aplica` → candidato | `sin_info` → revisar |
| PRU-22 | «Paciente nacida en 1953» | embarazo `no_aplica` → candidato | `sin_info` → revisar |

- **Qué pasó:** el criterio de embarazo solo aplica a mujeres de 50 años o menos. Para saberlo, el motor usa el **valor** de la edad que leyó la regla. En las tres notas la regla no obtuvo un valor firme: por la abreviatura, por haber varios números en la oración o porque solo está el año de nacimiento. El modelo sí confirmó que la edad está en rango (edad 28/28), pero devuelve un estado, no un número. Sin valor, el motor deja el embarazo en `sin_info`.
- **Consecuencia:** son las 3 revisiones evitables de S3. El error va en la dirección segura (R5), pero cuesta tres revisiones; dos de ellas son candidatas reales.
- **Lección:** en las tres notas la regla no obtuvo ningún número de edad, así que no hay un valor dudoso que rescatar. La condición de edad necesita su propia lectura del número. Dos opciones:
  - Leer abreviaturas como «41a» y calcular la edad desde el año de nacimiento.
  - Hacerle al modelo una pregunta más: «¿tiene 50 años o menos?».

## Citas

- **Cómo se midió:** la hipótesis fijó que una cita «apunta a la evidencia» si cubre la mitad de las palabras de la evidencia etiquetada o más. Esa medida contradice la convención acordada el 18-12, que cuenta la cita como correcta si la oración citada está **dentro** de la evidencia de referencia (como en PRU-06, donde la evidencia abarca dos oraciones).
- **Por qué cambia el resultado:** S3 corta la oración en el «;», así que su cita suele ser un fragmento de la referencia. Por ejemplo, cita «Sin insulina.» cuando la referencia es «Tratamiento: metformina…, enalapril 10 mg. Sin insulina.». Además, la cita está enmascarada y la referencia no.
- **Resultado con la convención del 18-12** (recuento *post hoc* con [`scripts/recontar_citas_exp02.py`](../../scripts/recontar_citas_exp02.py), que reutiliza las respuestas guardadas): **158 de 159** apuntan a la evidencia.
  - 157 están dentro de la referencia.
  - 1 la contiene y es más larga: en PRU-27, S3 cita dos oraciones que el divisor no separó.
  - La única cita equivocada es la de insulina en PRU-12. El estado es correcto (`no_cumple`), pero la cita es «Indicaciones: continuar tto, control con nefrología en marzo, eco renal.», que no menciona la insulina.
  - La causa es que la regla no reconoce «s/ insulinoterapia». Concluyó «no está en la lista de medicamentos» y citó la oración que dice «tto». Es un error de R2: la evidencia mostrada no respalda el estado.

## Después de la corrida: decide Jev, sin reglas (post hoc, 19-12)

Esta sección es *post hoc*: se escribió después de ver la prueba. Las cifras se recalcularon con las respuestas de Jev guardadas, sin llamar al modelo, usando [`scripts/medir_con_respuestas_guardadas.py`](../../scripts/medir_con_respuestas_guardadas.py).

1. **Parches a las reglas, descartados.** Primero se corrigieron los tres errores con cambios a las reglas:
   - Más señales de otra persona («su señora», «pareja»…).
   - Fechas tapadas antes de leer un valor.
   - «Pcte 41a» y «nacida en 1953» leídos como edad.
   - «Tto actual:» como lista de medicamentos.
   - Un descarte firme contradicho por el modelo pasa a revisión.

   La prueba subió a 28/28. Pero ese resultado es sobreajuste: cada cambio salió de mirar estas notas, y uno de ellos leyó «ERC etapa 3a» como 3 años, hasta que se acotó. El autor pidió no sobreajustar las reglas, y los cambios se descartaron.
2. **Cambio de diseño.** Con el código congelado (`5f8296f`), se midió una tercera variante: Jev decide con los umbrales del estudio y sin reglas.

   | Conjunto | S2 reglas | S3 reglas + Jev | Jev decide, sin reglas |
   |---|---|---|---|
   | Oficial (30) | 30/30 | 30/30 | 30/30 (210/210 criterios) |
   | Ajuste (12) | 4/12 | 10/12 | 10/12 (82/84) |
   | Prueba (28) | 13/28 | 23/28, 1 perdido | **24/28 (191/196), 0 perdidos, 0 «revisar» → candidato** |

   En oficiales y ajuste, las reglas no cambian nada cuando está Jev. En la prueba, su único efecto fue el candidato perdido de PRU-02. **Desde el 19-12 el asistente usa «decide Jev»**: `procesar` llama a `evaluar_nota(..., usar_reglas=False)`. Las reglas siguen como respaldo sin conexión (`--solo-reglas`) y para el 210/210 con solo reglas. Se comprobó de punta a punta con Jev en NOTA-025 (CA4: `hba1c` sin información y revisar) y NOTA-028 (CA5: insulina cumple y no candidato).
3. **Lo que sigue igual.** El código sigue leyendo el número en la oración que elige el modelo y la edad que usa el criterio de embarazo, así que los errores 2 (PRU-15) y 3 (PRU-11, PRU-12 y PRU-22) siguen ahí. Quedan como límites conocidos, sin corregir.
4. **Cautela.** El 24/28 es *post hoc*: la elección entre S3 y «Jev decide» se hizo viendo la prueba, aunque la diferencia es de una sola nota. Medir este diseño sin sesgo requiere notas nuevas.

## Qué no se hizo

- No se corrigió ningún error ni se volvió a correr. Las lecciones de arriba quedan como propuestas. Si se aplican, la medición sobre estas notas deja de ser ciega y habría que marcarla *post hoc*. Para medir de nuevo sin sesgo harían falta notas nuevas.
- No se revisó ninguna etiqueta: ninguno de los errores apunta a una etiqueta dudosa.
- La parte de EST-02 de exp-02 queda para la fase 6.
