# Asistente de tamizaje para estudios clínicos

Lee una nota clínica, la compara con los criterios de un estudio definido en un archivo y clasifica a la persona como **posible candidato**, **no candidato** o **revisar**. Cada criterio lleva la cita literal de la nota que lo respalda. Si la persona podría calificar, genera un aviso de 60 palabras o menos para el médico tratante. La decisión siempre es de las personas.

Todos los datos son ficticios. El estudio EST-01 es un ejemplo del desafío, no un protocolo real.

> **Estado (19-12-2026):** fases 0 a 6 listas, según la [spec](docs/spec-asistente-estudios.md): motor con reglas, CLI, notas difíciles propias, enmascarador de nombres con DeTars-PII, modelo de decisión Jev (Typesafe, en la nube) integrado en `tamizaje procesar` (sin respaldo con reglas desde el 21-12), evaluación principal con 28 notas de prueba ciegas, un segundo estudio ficticio (EST-02) y el borrador del archivo de estudio desde el texto. El diagrama del flujo está en [docs/arquitectura.html](docs/arquitectura.html).

## Uso

Requiere [uv](https://docs.astral.sh/uv/). `uv sync` instala todo, y el comando `tamizaje` lee las claves de un archivo `.env` en la raíz, que no se sube al repositorio. Si una variable ya existe en el entorno, esa tiene prioridad:

```
TYPESAFE_API_KEY=...   # Jev, el modelo que decide cada criterio (sin clave, el asistente no evalúa)
OPENAI_API_KEY=...     # solo para generar el borrador del estudio desde el texto (paso 1)
```

### Dónde va cada archivo

| Qué | Dónde | Quién lo escribe |
|---|---|---|
| Texto libre de los criterios | `estudios/<ID>/criterios.md` | El equipo científico |
| Archivo estructurado del estudio | `estudios/<ID>/estudio.yaml` | El modelo propone un borrador y una persona lo revisa y lo aprueba |
| Notas a evaluar | `notas/notas_clinicas.csv` (o cualquier CSV, con `--notas`) | El sistema clínico |
| Fichas, avisos, registro y datos faltantes | `resultados/` | El asistente |

`03_estudios_clinicos/` guarda los datos originales del desafío y no se modifica. `estudios/EST-01/criterios.md` y `notas/notas_clinicas.csv` son copias de esos archivos.

### Paso a paso con un estudio nuevo

```bash
uv sync
# 0. Dejar el texto en estudios/EST-03/criterios.md
uv run tamizaje estudio estructurar EST-03     # 1. el modelo propone estudios/EST-03/estudio.yaml (borrador)
#    2. una persona revisa el archivo y resuelve la lista `pendientes`
uv run tamizaje estudio validar EST-03                         #    revisa formato, citas del texto y ejemplos
uv run tamizaje estudio aprobar EST-03                         # 3. lo aprueba la persona responsable
uv run tamizaje procesar --estudio EST-03 --todas            # 4. evalúa notas/notas_clinicas.csv
uv run tamizaje procesar --estudio EST-03 --nota NOTA-003    #    una nota, con el detalle en pantalla
uv run tamizaje registrar PAC-303 visto --estudio EST-03       # 5. lo que hizo el médico: visto, acepta_evaluar o descarta
```

- El motor no usa un estudio en borrador, con pendientes o modificado después de aprobarse.
- `estructurar` no reemplaza un `estudio.yaml` ya aprobado.
- **Otro archivo de notas:** `--notas ruta/al/archivo.csv`. Por ejemplo, las del segundo estudio: `procesar --estudio EST-02 --notas notas/notas_EST-02.csv --todas`.
- **Notas sin evaluar:** si Jev no responde o la última barrera bloquea el envío, la nota no se evalúa con reglas: queda en `resultados/notas_sin_evaluar_<ID>.csv` y la revisa una persona.
- **Borrador con un modelo local:** `--modelo medgemma2:e4b`, servido por Ollama.

**Formato de las notas:** CSV en UTF-8 con las columnas `nota_id,paciente_id,tipo_identificador,sexo_biologico_codigo,medico_id,texto`. Los dos códigos siguen la Norma Técnica N°231: las listas están en `03_estudios_clinicos/codigos_n231/`.

### Evaluación y experimentos

```bash
uv run tamizaje evaluar --estudio EST-01 --conjunto oficial               # S1 y S2 contra las 30 notas etiquetadas
uv run tamizaje experimento exp-02 --conjunto prueba      # evaluación principal; se niega a correr con cambios sin commit
uv run tamizaje experimento exp-02 --estudio EST-02 --conjunto prueba
uv run tamizaje experimento exp-01 --modelo glide-0.8b|d1-2b|medgemma2-4b|jev   # los modelos locales necesitan dependencias extra: spec, sección 8
uv run tamizaje experimento exp-03 --modelo openai/gpt-6-luna --prompt v2
uv run pytest                                                             # con TAMIZAJE_CON_JEV=1, CA1–CA6 también con Jev
```

Las notas etiquetadas de cada experimento están en `datos_dificiles/` (EST-01) y en `estudios_ficticios/EST-02/prueba/`.

## Cómo funciona

1. **Archivo del estudio** (`estudios/EST-01/estudio.yaml`): cada criterio declara una clase de verificación (`rango_numerico`, `antiguedad`, `presencia` o `abierto`), sus términos, límites y ejemplos. El código no nombra ningún criterio de EST-01: todo lo específico está en el archivo.
2. **Datos personales:** correos, teléfonos y RUT se detectan con expresiones regulares, sin validar el dígito verificador. Los nombres se detectan con DeTars-PII, un modelo local que corre en CPU, más una heurística de mayúsculas como segunda red. Se eligió entre tres modelos porque no filtró ningún nombre ni tapó texto clínico ([comparación](experimentos/enmascarador/resultado.md)). Una última barrera revisa toda salida.
3. **Oraciones numeradas:** la cita se copia por posición desde la nota enmascarada, así que es literal por construcción y no trae datos personales.
4. **Reglas por clase:** negaciones, números, fechas como intervalos y listas de medicamentos. Si una lectura es dudosa, queda en «sin información» y el caso pasa a revisión.
5. **Modelo de decisión:** Jev, en la nube, responde preguntas cerradas por criterio («¿qué oración lo demuestra?», «¿qué dice la nota?») con una probabilidad. No escribe texto, así que no puede inventar una cita. Decide el modelo: si supera el umbral del estudio (0,90 cuando el estado deja fuera a la persona, 0,80 en el resto), vale su respuesta; si no, el criterio queda «sin información» y la nota va a revisión. Las reglas no deciden: el código solo lee el número o la fecha en la oración que eligió el modelo. Hasta el 19-12 las reglas firmes tenían prioridad; se quitó porque en la prueba ciega causaron el único candidato perdido (ver exp-02). Sin clave de Jev, `procesar` no evalúa; si Jev no responde o la última barrera bloquea el envío, esa nota queda en `resultados/notas_sin_evaluar_<ID>.csv` para revisión manual. Hasta el 21-12 esas notas se evaluaban con solo reglas; se quitó porque en las 50 notas difíciles las reglas solas no detectaron ningún candidato y fueron las que perdieron uno (PRU-02). Mandar todo a revisión es más seguro. El código de reglas se mantiene para leer números y fechas, validar el archivo del estudio y como sistema de comparación (S2).
6. **Resultado (R4):** si un criterio descarta, el resultado es no candidato; si falta alguno, revisar; si no, posible candidato.
7. **Códigos de la Norma Técnica N°231:** el sexo biológico y el tipo de identificador se traducen con las listas oficiales. El diagnóstico se codifica con CIE-10 (E11).

## Evaluación principal: exp-02 (28 notas de prueba ciegas)

Las 28 notas de prueba las escribió una sesión aparte, sin ver el código, y cubren siete dificultades: abreviaturas, negaciones, números engañosos, fechas, datos de otra persona, datos faltantes y datos personales. Las revisaron 4 revisores independientes y no se leyeron hasta después de la corrida. El sistema se congeló en un commit con la [hipótesis](experimentos/exp-02/hipotesis.md) escrita antes de correr, y se corrió **una sola vez**. Detalle en [experimentos/exp-02](experimentos/exp-02/resultado.md).

| Métrica | S1 palabras clave | S2 reglas | S3 asistente (reglas + Jev) |
|---|---|---|---|
| Candidatos perdidos (meta 0) | 5 | 1 | 1 |
| «Revisar» → candidato (meta 0) | 1 | 0 | 0 |
| «Revisar» → no candidato | 3 | 1 | 1 |
| Avisos equivocados | 2 | 4 | 1 |
| Revisiones evitables | 6 | 13 | 3 |
| Macro-F1 del resultado | 0,353 | 0,389 | **0,819** |
| Resultados correctos | 12/28 | 13/28 | **23/28** |
| Criterios correctos | 119/196 | 128/196 | **190/196** |

- **Métrica principal:** candidatos perdidos, porque R5 dice que un candidato nunca puede quedar como «no candidato». Después, «revisar» convertido en candidato, porque daría por resuelto un dato que falta. El costo se mide en revisiones evitables. Se informa macro-F1 y no exactitud porque las clases están desbalanceadas.
- **¿Vale la pena el modelo?** Sí, según las tres condiciones fijadas antes de correr:
  - S3 no tiene más errores peligrosos que S2.
  - Baja las revisiones evitables de 13 a 3.
  - Acierta 10 resultados más.
- **Reglas, umbral y modelo:** el modelo solo, sin reglas ni umbral, también acierta 23 de 28 y no pierde a PRU-02. En cambio, convierte un «revisar» en candidato (PRU-20): respondió con 0,53, y en S3 el umbral de 0,80 lo frena. En esta prueba las reglas causaron un error peligroso y no evitaron ninguno del modelo; el umbral evitó uno. Por eso, después de la prueba, el asistente pasó a decidir con Jev y el umbral, sin reglas (ver abajo).
- **Las reglas solas fallan por exceso de prudencia:** mandan a revisión 9 de los 10 candidatos. El modelo resuelve lo que las reglas dejan en duda: abreviaturas, «nunca ha participado en estudios», fechas escritas de otra forma.
- **Costo y privacidad:** USD 0,00023 por nota. Los 43 datos personales de las notas se taparon antes de salir del equipo, y no hubo citas no literales ni avisos largos.
- **Margen de error:** con 28 notas, un acierto del 82 % tiene un intervalo de confianza del 95 % que va aproximadamente del 64 % al 92 %.

### Tres errores explicados

**1. PRU-02: se pierde un candidato porque la insulina es de la esposa.** La nota dice «Viene con su señora, usuaria de insulina glargina…». La regla vio «insulina» sin negación, la leyó como firme y descartó al paciente. Sus señales de otra persona incluyen madre, hijo o esposa, pero no «señora». Jev respondió bien, pero ante una regla firme la fusión descarta lo que dice el modelo. Es el error más grave: un descarte no lo revisa nadie. La misma nota responde a la pregunta de la defensa: el asistente leyó bien la palabra y se equivocó de persona, algo que el médico, que conoce al paciente, nota de inmediato. Por eso el asistente avisa, cita la frase y no decide.

**2. PRU-15: la fecha del examen se lee como valor.** En «HbA1c del 18 de noviembre de 2026: 8,4 %» el lector de números tomó el 18 como valor de la HbA1c. Quedó fuera de rango y la persona salió como «no candidato», cuando debía ir a revisión. El modelo eligió la oración correcta, pero en los criterios numéricos el número lo lee el código. El lector ya ignora duraciones como «hace 10 años»; le falta ignorar las fechas.

**3. PRU-11, PRU-12 y PRU-22: la edad que confirma el modelo no llega al criterio de embarazo.** Ese criterio solo aplica a mujeres de 50 años o menos, y el motor usa el número de edad que leyó la regla. Con «Pcte 41a», «nacida en 1953» o una oración con varios números, la regla no obtiene un valor firme. El modelo confirma que la edad está en rango, pero no entrega el número, así que embarazo queda «sin información» y la nota va a revisión. Por eso hay 3 revisiones evitables, entre ellas una paciente embarazada (PRU-11) que debía salir «no candidato». El error va en la dirección segura, pero cuesta tiempo del equipo.

### Después de la prueba: decide Jev, sin reglas (post hoc)

Los errores no se corrigieron con parches a las reglas: probé corregirlos y la prueba subió a 28/28, pero ese resultado era sobreajuste, porque las reglas se ajustaban a estas mismas notas. Se cambió el diseño: **decide Jev con el umbral, y las reglas quedan solo como respaldo sin conexión** (el 21-12 también se quitó ese respaldo). La comparación usa las mismas respuestas de Jev ya guardadas:

| Conjunto | S3: reglas + Jev | Jev decide, sin reglas |
|---|---|---|
| Oficial (30) | 30/30 | 30/30 |
| Ajuste (12) | 10/12 | 10/12 |
| Prueba (28), post hoc | 23/28, 1 candidato perdido | **24/28, 0 candidatos perdidos** |

En oficiales y ajuste da lo mismo, y en la prueba desaparece el error 1. Los errores 2 y 3 siguen, porque el código todavía lee el número y la edad en la oración que elige el modelo. Quedan como límites conocidos. La cifra de la prueba es post hoc: el cambio se decidió después de verla.

## Otro estudio: EST-02 (10 notas de prueba ciegas)

EST-02 es un estudio ficticio de enfermedad renal crónica, escrito por el autor para comprobar que el motor no depende de EST-01. Tiene dos novedades: la VFG con el papel opuesto (aquí es requisito) y un criterio `abierto`, la expectativa de vida, que solo decide el modelo. El texto, las convenciones y la hipótesis se fijaron antes de que existieran las notas. Las 10 notas las escribió una sesión aparte que solo vio los criterios, y las revisó otra. La corrida es única, con el sistema congelado en `c965c4b` ([resultado](experimentos/exp-02/resultado-EST-02.md)).

| Métrica | Asistente | S1 palabras clave | S2 reglas |
|---|---|---|---|
| Candidatos perdidos | **0** | 3 | 0 |
| «Revisar» → candidato | **1** | 0 | 0 |
| Resultados correctos | **6/10** | 2/10 | 3/10 |
| Criterios correctos | **58/70** | 37/70 | 37/70 |

El motor corrió sin cambios de código y supera con amplitud a las reglas, pero **no cumple la regla fijada antes**: pedía al menos 7 de 10 y ningún error peligroso.

- **El error peligroso es de diseño.** En E2P-10, «junio de 2026» puede ser antes o después del límite. El código lo marcó como indecidible, pero el modelo lo resolvió con 0,88 y la nota salió candidata.
  - **Corrección:** se cambió el motor después de la corrida. Ahora una lectura indecidible queda `sin_info` y el modelo no la resuelve.
  - **Efecto, medido con las respuestas guardadas:** EST-02 pasa a 7/10 sin errores peligrosos, y los 70 resultados de EST-01 no cambian.
  - **Es post hoc:** la corrección se hizo viendo la nota que fallaba.
- **Dos candidatos van a revisión** (E2P-03 y E2P-04), cada uno con dos criterios bajo el umbral:
  - Una lista de medicamentos sin AINE. La convención de que cuenta como «no» quedó en la spec y no llegó a las `aclaraciones`, que es lo que lee el modelo.
  - Una histerectomía, que el modelo no tomó como «no embarazada».
  - Un «pronóstico favorable» que leyó con 0,78, bajo el umbral.
- **Aclaraciones agregadas después (post hoc).** El archivo pasó a decir que una lista sin AINE quiere decir que no los usa, y que una histerectomía descarta el embarazo. Con esas aclaraciones, Jev responde «no» con 1,00 donde antes dudaba. Volviendo a consultarlo en las mismas notas, junto con la corrección de las fechas, el resultado sube a **8/10 sin errores peligrosos** ([corrida](experimentos/exp-02/corridas/EST-02-prueba-20261219-161124)). Después se corrigió cómo se leen las aclaraciones del YAML (se cortaban en cada coma) y se consultó a Jev de nuevo en las 80 notas: EST-01 no cambia (30/30, 10/12, 24/28) y EST-02 llega a **9/10**, porque E2P-04 pasa de 0,78 a 0,82, justo sobre el umbral ([detalle](experimentos/exp-02/resultado-EST-02.md#aclaraciones-leídas-enteras-post-hoc)).
- **Una nota quedó sin modelo.** El enmascarador tomó «AINE» por un nombre de persona. La última barrera bloqueó el envío y la nota se evaluó con reglas, con el resultado correcto.

## Errores por criterio y curva de umbrales (asistente actual, post hoc)

Ambas tablas salen de las 50 notas difíciles: ajuste y prueba de EST-01, y prueba de EST-02. Se calcularon con las respuestas de Jev de la última corrida, sin volver a consultarlo ([`scripts/curva_umbral.py`](scripts/curva_umbral.py)). Las 30 oficiales no se incluyen porque salen de una plantilla y dan 30/30 con cualquier umbral. Ninguna de estas notas es ya ciega, así que las tablas muestran el costo de cada umbral, pero no sirven para elegirlo.

**Errores por criterio**, con los umbrales actuales:

| Criterio | Esperado → obtenido | Veces | Causa |
|---|---|---|---|
| EST-01 embarazo | no_aplica o cumple → sin_info | 3 | La edad escrita como «41a» o año de nacimiento no se lee, y el criterio depende de ella (error 3) |
| EST-01 hba1c | cumple → no_cumple | 1 | La fecha leída como valor (PRU-15, error 2) |
| EST-01 insulina, otro_estudio, renal | → sin_info | 3 | Revisiones evitables. En AJU-02 y AJU-08 Jev responde «sin dato» (0,87 y 0,57). En PRU-21 acierta con 0,82, pero una respuesta que deja fuera a la persona necesita 0,90 |
| EST-02 edad, diagnóstico, expectativa de vida, diálisis | varios | 4 | E2P-07: el enmascarador tapó «AINE» y la nota se evaluó con reglas |
| EST-02 vfg | no_cumple → sin_info | 1 | Varias VFG con fecha en la nota (E2P-06) |
| EST-02 embarazo | no_aplica → sin_info | 1 | La edad abreviada, igual que en EST-01 |

Ningún error deja fuera a un candidato. Casi todos mandan a revisión a alguien que no lo necesitaba. El único que cambia el resultado hacia un lado peligroso es PRU-15, y queda en «no candidato» en vez de «revisar».

**Curva de umbrales.** Un umbral más alto deja pasar solo las respuestas de Jev más seguras. El resto queda «sin información» y la nota va a revisión. Por eso, al subirlo, bajan los errores peligrosos y suben las revisiones:

| Umbral (general / descarta) | Resultados correctos | Candidatos perdidos | «Revisar» → candidato | Revisiones evitables |
|---|---|---|---|---|
| 0,00 / 0,00 (Jev sin umbral) | 42/50 | 0 | 1 | 5 |
| 0,50 / 0,50 | 42/50 | 0 | 1 | 5 |
| 0,60 / 0,60 | 43/50 | 0 | 0 | 5 |
| 0,70 / 0,70 | 42/50 | 0 | 0 | 6 |
| **0,80 / 0,90 (actual)** | **43/50** | **0** | **0** | **6** |
| 0,90 / 0,90 | 42/50 | 0 | 0 | 7 |
| 0,95 / 0,95 | 39/50 | 0 | 0 | 10 |

Bajo 0,60 aparece un «revisar» convertido en candidato: AJU-10, donde Jev da la HbA1c por cumplida con 0,55. Sobre 0,90 las revisiones evitables suben rápido. Entre 0,60 y 0,90 la diferencia es de una nota, menos de lo que estas 50 notas permiten distinguir. Los umbrales actuales se fijaron antes de la prueba y se mantienen. Que 0,60 dé lo mismo aquí no basta para bajarlos: el margen frente al error peligroso sería de solo 0,05.

## Del texto al archivo: exp-03

Un modelo generativo propone el archivo del estudio desde el texto de criterios (`tamizaje estudio estructurar`). El borrador queda en `estudios/<ID>/estudio.yaml`, en estado borrador y con pendientes, y solo una persona lo aprueba ([resultado](experimentos/exp-03/resultado.md)).

| Modelo y prompt | Campos correctos (EST-01 + EST-02) | 30 oficiales con el borrador sin revisar | Candidatos perdidos |
|---|---|---|---|
| MedGemma 2 4B (local), v1 | 144/154 | 14/30 | 0 |
| GPT-6 Luna (OpenAI), v1 | 145/154 | 13/30 | **3** |
| GPT-6 Luna, v2 (post hoc) | 152/154 | 25/30 | 0 |
| GPT-6 Luna, v2, otra corrida (20-12) | 152/154 | 20/30 | **3** |
| GPT-6 Sol y GPT-6.2 Sol, v2 (20-12, dos corridas cada uno) | 152/154 | 25/30 | 0 |

Que acierte casi todos los campos no basta.

- **Con el prompt v1, GPT-6 Luna pierde 3 candidatos.** Agregó «usa insulina» como frase que decide, y el motor la encuentra dentro de «No usa insulina». La comparación por campos no lo ve, pero la validación sí: los ejemplos del propio texto fallan, el borrador queda con pendientes y el motor se niega a usarlo.
- **El prompt v2 explica cómo usa el motor cada campo** y corrige esos errores. Lo que aún falta (por ejemplo, que las notas digan «estudio» sin «clínico») no está en el texto: lo aporta la revisión humana.
- **Luna no es estable y Sol no acierta más** ([detalle](experimentos/exp-03/resultado.md#cuarta-corrida-gpt-6-sol-20-12)). Con el mismo prompt y temperatura 0, otra corrida de Luna puso «embarazo» como equivalente de «cumple», y «Test de embarazo negativo.» deja fuera a 3 candidatos. Sol empata con la mejor corrida de Luna, es más estable y cuesta unas 20 veces más (USD 0,02 por estudio). Según la regla fijada antes, Luna sigue por defecto (`--modelo openai/gpt-6-sol` para usar Sol). Lo que protege es la revisión y la aprobación de una persona, no el modelo.

## Resultados preliminares (fase 1, solo reglas)

30 notas oficiales etiquetadas. Estas notas salen de una plantilla, así que este resultado comprueba los criterios de aceptación, **no mide la calidad** con notas reales. La evaluación principal usará notas difíciles escritas aparte.

| Métrica | S1 palabras clave | S2 reglas |
|---|---|---|
| Candidatos perdidos (meta 0) | 5 | 0 |
| Avisos equivocados | 7 | 0 |
| Macro-F1 del resultado | 0,493 | 1,000 |
| Revisiones evitables | 5 | 0 |
| Macro-F1 por criterio | 0,608 | 1,000 |
| Criterios acertados | 181/210 | 210/210 |

S1 es la regla simple de palabras clave: busca los términos del archivo y una negación delante, sin leer números ni fechas. En una exclusión que se mide con un número, como la VFG, ver el término solo dice que se midió: S1 la da por no cumplida, salvo que aparezca una frase como «ERC etapa 4». Esta regla se agregó después de ver una primera versión de S1 que tomaba cualquier mención de la VFG como exclusión y perdía los 10 candidatos: así no servía de comparación. Por eso marca «cumple» en una HbA1c de 6,8 %, no entiende «Test de embarazo negativo» y no puede saber si una mujer tiene más de 50 años.

## Resultados de exp-01: modelo de decisión (ajuste, 12 notas difíciles)

Cada corrida está en [experimentos/exp-01](experimentos/exp-01/resultado.md). «Modelo solo» es el modelo sin reglas ni umbral; S3 es el asistente con reglas y modelo.

**Asistente completo, con el prompt v3 y la fusión nueva:**

| | Jev v3 (elegido) | GLiDE-0.8B v3 (alternativa local) |
|---|---|---|
| Resultados correctos | **10/12** | 5/12 |
| Criterios correctos | **82/84** | 76/84 |
| Candidatos perdidos / «revisar» → candidato | 0 / 0 | 0 / 0 |
| Notas oficiales | 210/210 | 210/210 |
| Segundos por nota | 1,2 | 3,1 |
| Costo por nota | USD 0,00022 | USD 0 |

**Cautela:** las correcciones del prompt y de la fusión se hallaron mirando estas 12 notas, así que estas cifras podían estar infladas. En la prueba ciega (exp-02) el asistente acertó 23 de 28 (82 %), casi igual que en ajuste (83 %).

**Primera comparación, con el prompt v1 (modelo solo y S3):**

| | GLiDE-0.8B | d1-2B | Jev |
|---|---|---|---|
| Peso | 1,5 GB | 3,9 GB | — |
| Segundos por nota (media) | 2,18 | 2,59 | 1,54 |
| Candidatos perdidos con S3 | 0 | 0 | 0 |
| Criterios acertados, S2 → S3 | 65 → 75 de 84 | 65 → 74 de 84 | 65 → 77 de 84 |
| Modelo solo: acierto en criterios | 83,3 % | 85,7 % | 94,0 % |
| ECE del modelo solo | 0,050 | 0,086 | 0,009 |
| Costo por nota | USD 0 | USD 0 | USD 0,00015 |

- **Elección (19-12):** el modelo del asistente es **Jev**, porque funciona mejor: con el asistente completo acierta 10 de 12 notas y 82 de 84 criterios, frente a 5 y 76 de GLiDE, sin perder candidatos. Los dos modelos locales cumplen la regla y quedan como alternativas probadas; el 18-12 se había elegido GLiDE-0.8B por ser el más liviano (1,5 GB).
- **Costo y servicio externo:** Jev cuesta unos USD 0,00022 por nota (cobra por token de entrada; la salida es gratis). Es un servicio externo y pagado: sin conexión o clave, el asistente no evalúa. Quien necesite funcionar sin servicios pagados puede usar GLiDE-0.8B local, sin costo y con peor resultado.
- **El modelo suma en los criterios, no todavía en el resultado por nota:** S3 acierta 4 de 12 resultados con los modelos locales, igual que las reglas. Con estas notas difíciles el asistente local manda todas a revisión y no identifica ningún candidato: basta un criterio sin confirmar para que la nota quede en revisión.
- **Seguridad (en ajuste):** ningún candidato perdido con S3. El modelo solo sí los pierde (hasta 2 con d1-2B), y por eso se usa junto con las reglas. En la prueba ciega no se repitió: las reglas causaron un candidato perdido, y lo que frenó el único error peligroso del modelo fue el umbral (ver exp-02).
- **MedGemma 2 4B** (6,6 GB, generativo médico vía Ollama), probado como otro enfoque: solo, acierta el 92,9 % de los criterios de ajuste, con ECE 0,028. Pero cuando un dato no se menciona responde «la nota dice que no» en vez de «no lo dice», y convierte casos de revisión en posibles candidatos. Por eso se descartó. Gemini Decision 2 queda como comparación opcional.

## Privacidad y costo

- A Jev solo llega texto enmascarado: DeTars-PII, una heurística de mayúsculas y regex para teléfonos, correos y RUT. Antes de cada solicitud, `modelo_nube.revisar_solicitud` la bloquea si detecta un dato personal.
- Typesafe declara que no entrena con las solicitudes de sus clientes. Con pacientes reales haría falta un contrato y la aprobación del responsable de privacidad (existe además ZDR enterprise).
- La clave va en `.env` (`TYPESAFE_API_KEY`) y el comando `tamizaje` la carga solo (python-dotenv).
- Costo: USD 0,00022 por nota en ajuste (exp-01) y USD 0,00023 en la prueba (exp-02), a USD 0,042 por millón de tokens de entrada; la salida es gratis. Tiempo: 1,2 s por nota en exp-01, con el enmascarado incluido.
- Sin clave de Jev no se evalúa ninguna nota: nada sale del equipo sin el servicio contratado.

## Resultado del enmascarador de nombres (72 notas, 12 nombres)

| Modelo | Nombres filtrados | Caracteres de más |
|---|---|---|
| **DeTars-PII (elegido)** | **0** | **0** |
| GLiNER2-PII | 1 | 258 |
| BSC MEDDOCAN | 0 | 31 |

Detalle en [experimentos/enmascarador](experimentos/enmascarador/resultado.md). Con 12 nombres, cero filtraciones no garantiza cero en notas reales.

## Límites

- **Dependencia de un servicio externo y pagado:** el modelo de decisión está en la nube y tiene un costo por nota. La alternativa sin costo es GLiDE-0.8B local, con peor resultado (5 de 12 en ajuste).
- Las notas propias son inventadas: muestran fallas ante dificultades conocidas, no el rendimiento en un hospital.
- **Las notas de prueba ya no son ciegas:** el cambio a «decide Jev» se decidió después de verlas. Para medirlo sin sesgo harían falta notas nuevas.
- **El modelo puede equivocarse con confianza:** con alta probabilidad, el umbral no lo frena.
- **El lector de números confunde fechas con valores** («HbA1c del 18 de noviembre»). La edad escrita como «41a» o como año de nacimiento no llega al criterio de embarazo, y la nota va a revisión.
- **Fechas parciales:** desde la corrección, una fecha que cruza el límite va siempre a revisión. No se midió con notas nuevas.
- **El enmascarador puede tomar un término del estudio por un nombre** («AINE»): la barrera bloquea el envío y la nota queda sin evaluar, para revisión manual.
- **El borrador del archivo no reemplaza la revisión:** aun con el mejor modelo y prompt, falta lo que el texto no dice.
- 28 notas de prueba dan un intervalo amplio: el acierto real podría estar entre el 64 % y el 92 %.
- La decisión final es de las personas: el asistente solo ve lo escrito y puede equivocarse con confianza.

## Qué falta medir

- **La corrección de las lecturas indecidibles y las aclaraciones que faltan en EST-02,** con notas nuevas: las 10 de EST-02 ya no son ciegas.
- **El prompt v2 de `estructurar` con un tercer estudio:** se escribió conociendo los errores en EST-01 y EST-02.
- **El diseño «decide Jev» y las correcciones pendientes (fechas y edad)**, con notas nuevas escritas aparte. Las 28 de prueba ya no son ciegas.
- **El rendimiento con notas reales:** las notas propias son inventadas.
