# Asistente de tamizaje para estudios clínicos

> Solución al **desafío técnico de [Talento UC CHRISTUS](https://talento.ucchristus.ai/)**, problema 3: «Estudios clínicos: aviso al médico de un posible candidato».

Lee una nota clínica, la compara con los criterios de un estudio y responde **posible candidato**, **no candidato** o **revisar**. Cada criterio muestra la frase exacta de la nota que lo respalda. Si la persona podría calificar, genera un aviso breve para su médico, que es quien decide.

```text
$ uv run tamizaje procesar --estudio EST-01 --nota NOTA-035 --guardadas

NOTA-035 · PAC-335 · sexo 1 · Hombre (N°231) · CIE-10 E11
Resultado: candidato
  Edad de 40 a 75 años: cumple [modelo p=1.00]
      «Paciente hombre de 43 años.»
  Usa insulina (excluye): no cumple [modelo p=1.00]
      «No usa insulina.»
  … (5 criterios más)

Aviso: PAC-335 podría ser candidato para EST-01 (E11). Cumple: edad, diagnóstico de DM2, HbA1c.
Sin exclusión por: embarazo, función renal, insulina, otro estudio. Vea las citas en la ficha.
Usted decide si conversa con el paciente.
```

## En resumen

- **Qué comparé:** palabras clave, reglas escritas a mano, un modelo generativo médico, modelos de decisión locales y en la nube, y reglas combinadas con un modelo.
- **Qué elegí:** un modelo de decisión que elige la frase y responde con una probabilidad. Si no está seguro, la nota va a revisión.
- **Cómo le va:** en las 30 notas del desafío con respuesta, mi asistente acierta 30. El método simple de comparación que pide el desafío, buscar palabras clave, acierta 15 de esas mismas 30 y descarta por error a 5 de los 10 candidatos.
- **Prueba más exigente:** las notas del desafío siguen una misma plantilla, así que agregué 50 ficticias más difíciles: 12 para desarrollar y 38 para evaluar. La primera vez que mi asistente vio esas 38, acertó 29; palabras clave acertó 14.
- **Costo:** USD 0,00024 por nota. En las notas probadas, ningún dato personal salió del equipo.

EST-01 es el estudio de diabetes tipo 2 del desafío. Todos los datos son ficticios. Ver también el [diagrama interactivo](docs/arquitectura.html) (se descarga y se abre en el navegador) y la [especificación](docs/spec-asistente-estudios.md) usada durante el desarrollo.

## Probarlo sin clave

Requiere [uv](https://docs.astral.sh/uv/). El modelo está en la nube y necesita una clave, pero el repositorio trae guardadas sus respuestas para estas notas:

```bash
uv sync
uv run tamizaje procesar --estudio EST-01 --todas --guardadas        # evalúa las 60 notas del desafío
uv run tamizaje evaluar --estudio EST-01 --conjunto oficial          # compara con la respuesta correcta: 30 notas del desafío
uv run tamizaje evaluar --estudio EST-01 --conjunto prueba           # lo mismo con 28 de las notas que agregué
uv run pytest                                                        # pruebas automáticas del código
```

La primera vez descarga el modelo local que oculta los nombres. Tarda entre 1,4 y 4 s por nota.

## Cómo llegué a la solución

**La idea inicial** fue usar un modelo de decisión, como Jev: en vez de redactar, elige entre opciones cerradas y entrega una probabilidad. También pensé en entrenar un modelo propio, por ejemplo con fine-tuning de un BERT. Lo descarté pronto: 30 notas con respuesta, todas con la misma plantilla, no alcanzan.

**La forma de trabajo** fue probar varias alternativas, medirlas con las mismas notas y seguir con la mejor, inspirado en [autoresearch](https://github.com/karpathy/autoresearch), de Karpathy. Usé la IA para probar rápido las ideas que tenía y así decidir con datos. Cada experimento tiene su hipótesis escrita antes de correr.

### Los enfoques que comparé

Todos leyeron las mismas 12 notas difíciles. Cada nota tiene 7 criterios, así que hay 84 respuestas que comparar con la correcta. En esta tabla, cada modelo responde sin ayuda de las reglas:

| Enfoque | Criterios correctos (de 84) | Candidatos descartados por error | Avisados como candidatos aunque faltaba un dato | Aprendizaje |
|---|---|---|---|---|
| Palabras clave (la regla simple) | 60 | 4 | 0 | No entiende números, fechas ni contexto |
| Reglas escritas a mano | 65 | 0 | 0 | Demasiado prudentes: no reconocen a ningún candidato y casi todo va a revisión |
| Modelo de decisión local: GLiDE-0.8B | 70 | 1 | 0 | Gratis y privado, pero acierta menos |
| Modelo de decisión local: d1-2B | 72 | 2 | 1 | Más grande y no más seguro |
| Modelo generativo médico local: MedGemma 2 4B | 78 | 0 | **3** | Lee casi tan bien como Jev, pero se equivoca muy seguro con fechas y valores contradictorios |
| Modelo de decisión en la nube: Jev | **79** | 0 | 1 | El que más acierta, y la probabilidad que informa coincide con lo que acierta |

Elegido Jev, probé dos formas de usarlo. Aquí se cuentan notas completas, no criterios:

| Forma de usar Jev | Aciertos en las 12 notas para desarrollar | Aciertos en 28 notas para evaluar | Decisión |
|---|---|---|---|
| Combinado con las reglas | 10 | 23, con 1 candidato descartado por error | Descartada: una regla se equivocó y anuló la respuesta correcta de Jev |
| **Sin reglas; si la probabilidad es baja, la nota va a revisión** | 10 | **24, sin candidatos descartados por error** | **Elegida** |

La versión sin reglas se probó después de ver el error de la otra, en las mismas notas. Luego corregí los errores que quedaban en [un último ciclo](experimentos/exp-04/resultado.md).

También comparé [tres modelos para ocultar nombres](experimentos/enmascarador/resultado.md) y [cuatro para pasar los criterios de texto a un archivo](experimentos/exp-03/resultado.md). El detalle de los enfoques está en [exp-01](experimentos/exp-01/resultado.md) y [exp-02](experimentos/exp-02/resultado.md).

### Cómo quedó

Ocultar datos personales → numerar las oraciones → preguntar al modelo por cada criterio → resultado, ficha y aviso.

- **La cita no se puede inventar.** El modelo elige el número de la oración y el código la copia.
- **Ante la duda, «revisar».** Una respuesta vale desde 0,80 de probabilidad, o 0,90 si deja fuera a la persona.
- **El código lee los números y las fechas** en la oración que eligió el modelo. Comparar 7,4 con 7,5 es aritmética.
- **Cada estudio es un archivo.** Los criterios vienen en texto libre, así que GPT-6 Luna (OpenAI) los estructura en un YAML, y una persona lo revisa y aprueba. Así se pueden agregar otros estudios sin cambiar el código.

## Resultados

Un **acierto** es una nota en que el resultado coincide con la respuesta correcta. El error más grave es **descartar a un candidato**: la persona calificaba, quedó como «no candidato» y nadie la vuelve a revisar. Por eso es la métrica principal.

La tabla compara el método de palabras clave con mi asistente, en las mismas notas:

| Notas | Palabras clave | Mi asistente |
|---|---|---|
| 30 del desafío | 15 aciertos, 5 candidatos descartados | **30 aciertos, 0 descartados** |
| 28 agregadas, mismo estudio | 12 aciertos, 5 candidatos descartados | **28 aciertos, 0 descartados** |
| 10 agregadas, otro estudio | 2 aciertos, 3 candidatos descartados | **8 aciertos, 0 descartados** |

**Qué concluir:**

- **Con notas nuevas del mismo estudio, espero cerca de 8 aciertos de cada 10, no 28 de 28.** La primera vez que vio esas 28 notas acertó 23 y descartó por error a 1 candidato; después lo corregí mirando esos errores.
- **Mi asistente acierta más que las palabras clave** en los tres grupos de notas.
- **Sirve para otro estudio, pero necesita ajuste.** El segundo (EST-02, enfermedad renal, inventado para esta prueba) funcionó sin cambiar el código, pero la primera vez acertó 6 de 10 y mi meta era 7. Además, avisó como candidata a una persona a la que le faltaba un dato; ese error ya está corregido.
- **Los errores que quedan cuestan tiempo, no candidatos:** en las 2 notas que no acierta, manda a revisión un caso que se podía resolver con la nota.

### Errores por criterio

En las 28 notas agregadas para el estudio del desafío, cada criterio se responde 28 veces. Edad, diagnóstico y función renal no tuvieron errores; los demás:

| Criterio | Errores la primera vez | Errores hoy | Causa principal |
|---|---|---|---|
| Embarazo | 3 | 2 | El código no siempre logra leer la edad, por ejemplo «41a» o el año de nacimiento. Hoy ya no cambia el resultado de la nota |
| HbA1c | 2 | 0 | Leía la fecha del examen, o un valor antiguo, como si fuera el valor actual |
| Insulina | 1 | 0 | La usaba la esposa, no el paciente |
| Otro estudio clínico | 0 | 1 | Jev acierta, pero sin la seguridad que se exige para descartar |

El detalle del segundo estudio y el efecto de cambiar el mínimo de probabilidad están en [umbrales y errores](experimentos/exp-02/umbrales-y-errores.md).

## Tres errores explicados

1. **Atribuyó al paciente la insulina de su esposa (PRU-02, corregido).** La nota dice «viene con su señora, usuaria de insulina». Una regla escrita a mano vio la palabra «insulina» y descartó a un candidato, aunque Jev había respondido bien. Es el error más grave que encontré, y por eso quité las reglas.
2. **Duda con varias mediciones (E2P-06, vigente).** La nota trae tres valores de función renal, de 2024, marzo y noviembre de 2026. Vale el último, pero Jev reparte su probabilidad entre dos frases y la nota va a revisión.
3. **Duda con una frase indirecta (E2P-04, vigente).** Hay que saber si la expectativa de vida es menor a un año, y la nota solo dice «pronóstico favorable». Jev responde bien, pero con 0,77 de probabilidad; el mínimo es 0,80, y un candidato va a revisión.

**Por qué la decisión final no debe ser del asistente:** en el primer caso, el médico que conoce al paciente nota el error de inmediato. El asistente solo ve lo escrito, y también puede equivocarse con una probabilidad alta. Por eso muestra la frase y no decide.

## Privacidad

- **Se oculta en el equipo, antes de todo:** nombres, teléfonos, correos y RUT.
- **Hay una segunda revisión** antes de cada envío y de cada salida. Si encuentra un dato personal, la nota no se envía.
- **Si el modelo que oculta nombres no carga, no se evalúa ninguna nota.**
- **Qué sale del equipo:** la nota sin datos personales y los criterios, a Typesafe (Jev). A OpenAI (GPT-6 Luna), solo el texto de los criterios.
- **Con pacientes reales** haría falta un contrato con el proveedor y la aprobación del responsable de privacidad.

## Costo

| Uso | Costo |
|---|---|
| Evaluar una nota con Jev | USD 0,00024 (unos USD 0,24 por cada 1.000) |
| Estructurar los criterios de un estudio con GPT-6 Luna, una vez | cerca de USD 0,001 |
| Ocultar los nombres, en el equipo | USD 0 |

Sin pagar se puede repetir la evaluación con las respuestas guardadas, pero no evaluar notas nuevas. La alternativa local (GLiDE-0.8B) acertó 5 de las 12 notas para desarrollar; Jev acertó 10.

## Límites

- **Las notas son inventadas.** Muestran dónde falla, no cómo le iría en un hospital.
- **Son pocas.** Con 23 aciertos en 28 notas, el porcentaje real de aciertos podría estar entre el 64 % y el 92 %.
- **Hacen falta notas nuevas** para medir la versión actual, porque ya se corrigió mirando estas.
- **Depende de un servicio externo** para evaluar notas nuevas.
- **El modelo puede equivocarse con una probabilidad alta,** y ahí nada lo frena.

## Uso de IA

Trabajé con **Claude Code** en todo el proyecto. Escribió el código, las pruebas y la documentación; yo elegí el problema, propuse el enfoque, tomé las decisiones y aprobé los archivos de estudio.

| Parte | Qué hizo la IA | Qué decidí o corregí |
|---|---|---|
| Diseño | Buscó modelos y redactó la especificación | Propuse el modelo de decisión, ocultar los datos en el equipo y que sirviera para otros estudios |
| Notas agregadas | Las escribió. Las 38 de evaluación, en sesiones que no veían el código | Aprobé cómo etiquetarlas. No las revisé una por una. |
| Errores | Después de ver los errores en las 28 notas, ajustó las reglas hasta acertarlas todas | Advertí que eso era sobreajuste y que las reglas quizá sobraban. Al medir sin ellas, no se descartó a ningún candidato, y las quité |
| Archivo del estudio | Un modelo propuso un archivo que descartaba por error a 3 candidatos | Sospeché de las instrucciones que le dábamos. Al reescribirlas no descartó a ninguno, pero al repetir la prueba volvió a fallar. Por eso una persona debe aprobar el archivo |

## Usarlo con un estudio nuevo

Copie `.env.example` como `.env` y complete las claves.

| Qué | Dónde |
|---|---|
| Criterios en texto libre | `estudios/<ID>/criterios.md` |
| Archivo del estudio | `estudios/<ID>/estudio.yaml` |
| Notas a evaluar | `notas/notas_clinicas.csv`, u otro CSV con `--notas` |
| Fichas, avisos, datos faltantes y registro | `resultados/` |

```bash
# 0. Dejar los criterios en estudios/EST-03/criterios.md
uv run tamizaje estudio estructurar EST-03                   # 1. propone estudio.yaml, en borrador
uv run tamizaje estudio validar EST-03                       # 2. una persona resuelve los pendientes y valida
uv run tamizaje estudio aprobar EST-03                       # 3. lo aprueba la persona responsable
uv run tamizaje procesar --estudio EST-03 --todas            # 4. evalúa las notas (o --nota NOTA-003)
uv run tamizaje registrar PAC-303 visto --estudio EST-03     # 5. visto, acepta_evaluar o descarta
```

- Un estudio sin aprobar, o modificado después de aprobarse, no se puede usar.
- Las notas que no se pudieron evaluar quedan en `resultados/notas_sin_evaluar_<ID>.csv`, para revisión manual.
- El CSV va en UTF-8 con las columnas `nota_id,paciente_id,tipo_identificador,sexo_biologico_codigo,medico_id,texto`, y los códigos siguen la Norma Técnica N°231.

## Carpetas

| Carpeta | Contenido |
|---|---|
| `03_estudios_clinicos/` | Datos originales del desafío, sin modificar |
| `estudios/`, `notas/` | Estudios, notas y respuestas guardadas |
| `datos_dificiles/`, `estudios_ficticios/` | Las 50 notas que agregué: 12 para desarrollar (`AJU-…`) y 38 para evaluar (`PRU-…` y `E2P-…`) |
| `experimentos/` | Hipótesis, corridas y resultados, incluidos los que fallaron |
| `src/`, `tests/`, `scripts/`, `docs/` | Código, pruebas, mediciones y documentos |
