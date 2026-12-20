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
- Después se probó un modelo externo, GPT-6 Luna (sección siguiente). El texto de criterios no trae datos de pacientes, así que enviarlo afuera no tiene problema de privacidad.
- Ningún borrador se aprobó.

## Segunda corrida: GPT-6 Luna (OpenAI)

Pedida por el autor después de ver MedGemma. Se usaron el mismo prompt, el mismo esquema y la misma comparación, sin razonamiento y con temperatura 0. Hipótesis previa en [hipotesis-gpt-6-luna.md](hipotesis-gpt-6-luna.md), commit `fe0a94d`. Corrida en [`corridas/openai_gpt-6-luna-20261219-150326`](corridas/openai_gpt-6-luna-20261219-150326).

| Estudio | Modelo | Criterios sin fallas | Campos correctos | Pendientes | Segundos | USD |
|---|---|---|---|---|---|---|
| EST-01 | MedGemma 2 4B | 4/7 | 73/77 (94,8 %) | 3 | 34 | 0 (local) |
| EST-01 | GPT-6 Luna | 5/7 | 74/77 (96,1 %) | 3 | 10 | 0,0010 |
| EST-02 | MedGemma 2 4B | 5/7 | 71/77 (92,2 %) | 5 | 36 | 0 (local) |
| EST-02 | GPT-6 Luna | 5/7 | 71/77 (92,2 %) | 2 | 10 | 0,0011 |

El costo sale de los tokens que informa la API (1830 de entrada y 1557 de salida en EST-01) y del precio publicado: USD 0,10 por millón de tokens de entrada y USD 0,50 por millón de salida.

**Efecto en pacientes (EST-01, solo reglas, 30 notas oficiales):**

| Archivo | Resultados correctos | Candidatos perdidos | Revisiones evitables |
|---|---|---|---|
| A mano | 30/30 | 0 | 0 |
| Borrador de MedGemma | 14/30 | 0 | 16 |
| Borrador de GPT-6 Luna | 13/30 | **3** | 13 |

**GPT-6 Luna acierta más campos, pero su borrador es más peligroso.** La comparación por campos no lo detecta. La validación sí lo avisa.

- **Pierde 3 candidatos (NOTA-006, NOTA-035 y NOTA-051).** Agregó «usa insulina» como frase equivalente a usar insulina. El motor confía en los equivalentes tal como están escritos y no mira la negación, así que encuentra «usa insulina» dentro de «No usa insulina» y descarta al paciente.
  - Ninguno de los 11 campos comparados lo registra, porque los equivalentes no están entre ellos.
  - La validación sí lo detecta: el ejemplo «No usa insulina» da `cumple` y queda en `pendientes`, así que el borrador no se puede usar sin revisión.
  - En EST-02 pasó lo mismo con la diálisis: el equivalente «está en diálisis» aparece dentro de «no está en diálisis», así que el ejemplo da `cumple`.
- **La edad también se pierde,** pero por otra causa. Esta vez el modelo sí puso «años» entre los términos, pero marcó `numero_antes: false`. Así, la regla busca el número después de «años» y no lo encuentra.
- **«En los últimos 6 meses»:** quedó bien como ventana (`ventana_meses: 6`), pero el modelo agregó además `minimo_meses: 6`. La comparación lo cuenta como falla; en la clase `presencia` ese campo no se usa.
- **Expectativa de vida:** repitió el error de MedGemma y la clasificó como `rango_numerico` con máximo de 1 año, no como `abierto`.

| Predicción | Resultado |
|---|---|
| Del 95 % al 100 % de los campos | EST-01 sí (96,1 %); EST-02 no (92,2 %) |
| Expectativa de vida como `abierto` | ❌ salió `rango_numerico` |
| «En los últimos 6 meses» como ventana | ✅, con un `minimo_meses` sobrante |
| El error de la edad puede repetirse | ✅, por `numero_antes` |
| S2 acierta 25 o más de las 30 oficiales | ❌ 13 de 30, con 3 candidatos perdidos |
| Menos de USD 0,01 por estudio | ✅ unos USD 0,001 |

**Conclusión:** un modelo más capaz no evita la revisión humana. Lo que protege a los pacientes es que la validación pruebe el borrador con los ejemplos del propio texto y que el archivo no se pueda usar con pendientes. El porcentaje de campos correctos no basta como medida: los errores peligrosos estaban en campos que esa medida no compara.

## Tercera corrida: prompt v2 (post hoc)

Lo pidió el autor: los errores podían venir del prompt. El v2 explica cómo usa el motor cada campo, sin nombrar ningún criterio de los dos estudios salvo la edad:

- en un rango, el término es la palabra pegada al número;
- los equivalentes no llevan verbos, porque el motor los busca sin mirar la negación;
- cada campo se llena solo en su clase;
- lo que depende del juicio del médico es `abierto`.

La hipótesis previa está en [hipotesis-prompt-v2.md](hipotesis-prompt-v2.md), commit `5523bd8`. **Es post hoc:** el v2 se escribió conociendo los errores del v1, así que su resultado está inflado.

| Modelo y prompt | Campos EST-01 | Campos EST-02 | Pendientes EST-01 / EST-02 | 30 oficiales con el borrador sin revisar | Candidatos perdidos |
|---|---|---|---|---|---|
| MedGemma, v1 | 73/77 | 71/77 | 3 / 5 | 14/30 | 0 |
| MedGemma, v2 | 74/77 | 71/77 | 2 / 5 | 14/30 | 0 |
| GPT-6 Luna, v1 | 74/77 | 71/77 | 3 / 2 | 13/30 | 3 |
| **GPT-6 Luna, v2** | **76/77** | **76/77** | 1 / 4 | **25/30** | **0** |

Corridas: [`openai_gpt-6-luna-v2-20261219-154053`](corridas/openai_gpt-6-luna-v2-20261219-154053) y [`medgemma2_e4b-v2-20261219-153218`](corridas/medgemma2_e4b-v2-20261219-153218).

**Corrida de Luna repetida.** La primera versión del v2 ponía «HbA1c 8,4 %» como ejemplo de examen, y ese término es de EST-01. Lo detectó la prueba que impide que el código nombre criterios de un estudio. Se cambió por «LDL 130 mg/dL» y se repitió la corrida de Luna. Las cifras son las mismas, salvo los pendientes de EST-02 (1 → 4). La corrida con la filtración queda guardada en [`openai_gpt-6-luna-v2-20261219-153018`](corridas/openai_gpt-6-luna-v2-20261219-153018). La de MedGemma v2 se hizo con la versión filtrada y no se repitió: el criterio de HbA1c ya salía bien con el v1.

**GPT-6 Luna con el v2 corrige todos los errores del v1:**

- la edad lleva «años» y `numero_antes`;
- los equivalentes ya no tienen verbos;
- la ventana de 6 meses va en `ventana_meses`;
- la expectativa de vida sale `abierto`.

La única falla de campo es la unidad «años» de la edad, que no cambia nada. Con el borrador sin revisar, S2 acierta 25 de 30 notas oficiales y no pierde candidatos. Los 5 criterios que aún fallan son cosas que el archivo a mano aprendió de las notas y que el texto no dice:

- **otro estudio (4):** NOTA-012, NOTA-026, NOTA-035 y NOTA-052 dicen «participa en el estudio ABC-82» o «participó en un estudio», sin «clínico»;
- **diagnóstico (1):** en NOTA-014, «Diabetes mellitus tipo 1» debería contar como `no_cumple`, pero el borrador no la trae como equivalente.

**MedGemma casi no mejora,** aunque por otra causa. Ahora pone «años» en la edad y la edad se lee bien. Los errores que quedan en las 30 oficiales son estos:

- **Diagnóstico (29 de 30 notas):** el único término es «diabetes tipo 2». Las notas dicen «diabetes mellitus tipo 2», que no calza.
- **Otro estudio (4 notas):** las notas dicen «estudio» sin «clínico».
- **Edad (1 nota):** sigue usando `edad_maxima` para describir el rango de la edad. El código lo convierte en un `aplica_si` de la edad sobre sí misma, así que una persona de más de 75 queda `no_aplica` en vez de `no_cumple`.

Además deja un `minimo: 12` sobrante. No tiene efecto, porque `minimo_meses` está bien.

**Pendientes que quedan con Luna v2.** Ninguno es un error que cambie decisiones:

- **EST-02, expectativa de vida:** el ejemplo no se puede comprobar con reglas, porque el criterio es `abierto`. Es un falso aviso de la validación.
- **EST-02, AINE:** el borrador toma «ibuprofeno», «naproxeno» y «diclofenaco» como ejemplos sueltos con estado `sin_info`. El texto los nombra como medicamentos, no como frases de nota. El ejemplo está mal escrito; el criterio no.
- **EST-01, insulina:** el borrador copia como ejemplo «una lista de medicamentos con o sin insulina», que en el texto es una descripción y no una frase de nota.

La validación debería saltarse los ejemplos de criterios abiertos.

| Predicción (v2) | Resultado |
|---|---|
| Luna: 0 candidatos perdidos y 27 o más de 30 | 0 perdidos ✅; 25 de 30 ❌ |
| Luna: expectativa de vida `abierto` | ✅ |
| MedGemma mejora menos que Luna | ✅ (no mejora en las notas oficiales) |
| Menos pendientes que con el v1 | Luna en EST-01 ✅ (3 → 1), en EST-02 ❌ (2 → 4); MedGemma solo en EST-01 (3 → 2) |

**Conclusión:** el prompt sí explicaba buena parte de los errores de Luna. Con el v2 su borrador ya sirve como punto de partida: acierta 152 de 154 campos y no pierde candidatos. Aun así, no reemplaza la revisión humana, porque lo que el archivo a mano aprendió de las notas no está en el texto. Para el borrador se recomienda GPT-6 Luna con el v2 (unos USD 0,001 por estudio); MedGemma no alcanza.

## Cuarta corrida: GPT-6 Sol (20-12)

Lo pidió el autor: ¿pasar de Luna a Sol mejora el borrador? La hipótesis y la regla de decisión se fijaron antes de correr ([hipotesis-gpt-6.2-sol.md](hipotesis-gpt-6.2-sol.md)). `gpt-6.2-sol` y `gpt-6.1-sol` no aceptan correr sin razonamiento ni con temperatura 0. Por eso se compararon `gpt-6-sol` en las mismas condiciones que Luna y `gpt-6.2-sol` con el razonamiento mínimo (`low`). Todas las corridas usan el prompt v2.

| Modelo | Corrida | Campos | Pendientes EST-01 / EST-02 | 30 oficiales con el borrador sin revisar | Candidatos perdidos | USD por estudio |
|---|---|---|---|---|---|---|
| GPT-6 Luna | 19-12, referencia | 152/154 | 1 / 4 | 25/30 | 0 | 0,001 |
| GPT-6 Luna | 20-12 | 152/154 | 2 / 1 | **20/30** | **3** | 0,001 |
| GPT-6 Sol | 20-12, 1.ª | 152/154 | 0 / 1 | 25/30 | 0 | 0,020 |
| GPT-6 Sol | 20-12, 2.ª | 152/154 | 0 / 1 | 25/30 | 0 | 0,020 |
| GPT-6.2 Sol, `low` | 20-12, 1.ª | 152/154 | 2 / 3 | 25/30 | 0 | 0,025 |
| GPT-6.2 Sol, `low` | 20-12, 2.ª | 152/154 | 1 / 3 | 25/30 | 0 | 0,025 |

Para el costo se usaron USD 2 y 10 por millón de tokens de entrada y de salida para Sol (según agregadores de precios, sin confirmar en la página de OpenAI) y USD 0,10 y 0,50 para Luna. GPT-6.2 Sol no informó tokens de razonamiento, pero escribió un 30 % más de salida.

**Luna no es estable.** Con el mismo prompt, temperatura 0 y sin razonamiento, la corrida nueva de Luna puso `equivalentes: cumple: [embarazo]`. El motor busca los equivalentes literales, sin mirar la negación. Así, «Test de embarazo negativo.», que aparece en 11 notas oficiales, se lee como embarazo y la persona queda fuera: son 3 candidatos perdidos. Es el mismo tipo de error que «usa insulina» con el prompt v1. La validación no lo detecta, porque el borrador no trae ningún ejemplo de embarazo que lo contradiga.

**Sol no gana en calidad.** Las cuatro corridas de Sol dan lo mismo que la mejor de Luna: 152/154 campos y 25/30 notas. Los 5 criterios que fallan son los mismos de siempre: «estudio» sin «clínico» y la diabetes tipo 1, que el texto no trae. Ningún modelo puede sacar del texto lo que el texto no dice.

**Sol sí es más estable.** En sus dos corridas, GPT-6 Sol dio las mismas cifras, con diferencias solo en los nombres. Una de ellas agregó `equivalentes: cumple: [insuficiencia renal grave]`, que es inofensivo, porque las notas dicen la VFG y no esa frase.

| Regla fijada antes | GPT-6 Sol | GPT-6.2 Sol `low` |
|---|---|---|
| 0 candidatos perdidos en sus dos corridas | ✅ | ✅ |
| Más notas correctas que Luna en sus dos corridas (25 y 20) | ❌ (25 = 25) | ❌ (25 = 25) |
| No más pendientes que Luna | ✅ (0/1) | ❌ (2/3 y 1/3) |

| Predicción | Resultado |
|---|---|
| Sol iguala o supera a Luna (152/154, 25/30, 0 perdidos) | ✅ iguala |
| La mejora, si la hay, es pequeña | ✅ no hay mejora en calidad |
| Menos de USD 0,02 por borrador | ≈ (0,020 con GPT-6 Sol; 0,025 con 6.2) |

**Conclusión:** según la regla fijada antes, Luna sigue como modelo por defecto, porque Sol no acierta más. Lo que estas corridas mostraron, y la regla no consideraba, es que Luna a veces produce un borrador peligroso con el mismo prompt. La protección real no es el modelo, sino la revisión humana y la validación. Una validación que marque como pendiente un equivalente de `cumple` igual a un término del criterio («embarazo» en el criterio de embarazo) habría detectado este caso.
