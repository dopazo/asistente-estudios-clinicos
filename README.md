# Asistente de tamizaje para estudios clínicos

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
- **Prueba más exigente:** agregué 50 notas ficticias más difíciles, porque las del desafío siguen una misma plantilla.
- **Costo:** USD 0,00023 por nota. Ningún dato personal sale del equipo en las notas probadas.

Todos los datos son ficticios. Ver también el [diagrama interactivo](docs/arquitectura.html) (se descarga y se abre en el navegador) y la [especificación](docs/spec-asistente-estudios.md).

## Probarlo sin clave

Requiere [uv](https://docs.astral.sh/uv/). El modelo está en la nube y necesita una clave, pero el repositorio trae guardadas sus respuestas para estas notas:

```bash
uv sync
uv run tamizaje procesar --estudio EST-01 --todas --guardadas        # evalúa las 60 notas del desafío
uv run tamizaje evaluar --estudio EST-01 --conjunto oficial          # aciertos en las 30 del desafío con respuesta
uv run tamizaje evaluar --estudio EST-01 --conjunto prueba           # aciertos en 28 de las notas que agregué
uv run pytest                                                        # pruebas automáticas del código
```

La primera vez descarga el modelo local que oculta los nombres. Tarda entre 1,4 y 4 s por nota.

## Cómo llegué a la solución

**La idea inicial** fue usar un modelo de decisión, como Jev: en vez de redactar, elige entre opciones cerradas y entrega una probabilidad. También pensé en entrenar un modelo propio, por ejemplo con fine-tuning de un BERT. Lo descarté pronto: 30 notas con respuesta, todas con la misma plantilla, no alcanzan.

**La forma de trabajo** fue probar varias alternativas, medirlas con las mismas notas y seguir con la mejor, inspirado en [autoresearch](https://github.com/karpathy/autoresearch), de Karpathy. Usé la IA para probar rápido las ideas que tenía y así decidir con datos. Cada experimento tiene su hipótesis escrita antes de correr.

### Los enfoques que comparé

Todos leyeron las mismas 12 notas difíciles, con 84 criterios en total:

| Enfoque | Criterios correctos | Candidatos perdidos | «Revisar» que salió candidato | Qué aprendí |
|---|---|---|---|---|
| Palabras clave (la regla simple) | 60 | 4 | 0 | No entiende números, fechas ni contexto |
| Reglas escritas a mano | 65 | 0 | 0 | Demasiado prudentes: no reconocen a ningún candidato y casi todo va a revisión |
| Modelo de decisión local: GLiDE-0.8B | 70 | 1 | 0 | Gratis y privado, pero acierta menos |
| Modelo de decisión local: d1-2B | 72 | 2 | 1 | Más grande y no más seguro |
| Modelo generativo médico local: MedGemma 2 4B | 78 | 0 | **3** | Lee bien, pero si un dato no aparece responde «no» en vez de «falta» |
| Modelo de decisión en la nube: Jev | **79** | 0 | 1 | El mejor, y su probabilidad es confiable |

Los modelos se compararon solos, con las mismas preguntas iniciales. Después mejoré la forma de usar Jev:

| Versión con Jev | 12 notas difíciles | 28 notas de prueba | Decisión |
|---|---|---|---|
| Combinado con las reglas | 10 correctas | 23 correctas, 1 candidato perdido | Descartada: una regla equivocada se impuso al modelo |
| **Solo, con un mínimo de probabilidad** | 10 correctas | **24 correctas, 0 perdidos** | **Elegida** |

Las 28 notas de prueba se usaron primero con la versión combinada; la elegida se midió después, con las mismas respuestas de Jev.

También comparé [tres modelos para ocultar nombres](experimentos/enmascarador/resultado.md) y [cuatro para pasar los criterios de texto a un archivo](experimentos/exp-03/resultado.md). El detalle de los enfoques está en [exp-01](experimentos/exp-01/resultado.md) y [exp-02](experimentos/exp-02/resultado.md).

### Cómo quedó

Ocultar datos personales → numerar las oraciones → preguntar al modelo por cada criterio → resultado, ficha y aviso.

- **La cita no se puede inventar.** El modelo elige el número de la oración y el código la copia.
- **Ante la duda, «revisar».** Una respuesta vale desde 0,80 de probabilidad, o 0,90 si deja fuera a la persona.
- **El código lee los números y las fechas** en la oración que eligió el modelo. Comparar 7,4 con 7,5 es aritmética.
- **Cada estudio es un archivo.** Un modelo propone el borrador desde el texto de los criterios, y una persona lo revisa y aprueba. Agregar un estudio no requiere programar.

## Resultados

La métrica principal es **candidatos perdidos**: personas que calificaban y quedaron como «no candidato». Es el error más grave, porque nadie las vuelve a revisar.

| Notas | Palabras clave | Asistente, primera vez que las vio | Asistente hoy |
|---|---|---|---|
| Desafío (30) | 15 correctas, 5 perdidos | — | **30 correctas, 0 perdidos** |
| Agregadas para EST-01 (28) | 12 correctas, 5 perdidos | **23 correctas, 1 perdido** | 25 correctas, 0 perdidos |
| Agregadas para un segundo estudio (10) | 2 correctas, 3 perdidos | **6 correctas, 0 perdidos** | 8 correctas, 0 perdidos |

**Qué concluir:**

- **Con notas nuevas, lo esperable es la columna «primera vez»:** cerca de 8 de cada 10 en EST-01. La columna «hoy» es más alta porque corregí el asistente después de ver esos errores.
- **Supera con claridad a las palabras clave** en los tres grupos.
- **Sirve para otro estudio, pero necesita ajuste.** El segundo (EST-02, enfermedad renal, inventado para esta prueba) funcionó sin cambiar el código, pero quedó bajo la meta de 7 que había fijado. Además, un caso de «revisar» salió como candidato, error que ya corregí.
- **Los errores que quedan son prudentes:** hoy todos mandan a revisión a alguien que no lo necesitaba.

Los errores por criterio y el efecto de cambiar el mínimo de probabilidad están en [umbrales y errores](experimentos/exp-02/umbrales-y-errores.md).

## Tres errores explicados

Son del asistente actual, en las notas que agregué:

1. **No lee la edad en «41a» (PRU-11).** Embarazo solo aplica hasta los 50 años. Sin la edad, el criterio queda «sin información», y una paciente embarazada va a revisión en vez de quedar como «no candidato».
2. **Confunde «AINE» con el nombre de una persona (E2P-07).** Lo oculta por privacidad, y la nota queda sin evaluar.
3. **Duda porque la insulina es de la madre (AJU-08).** La nota dice «madre usuaria de insulina». El modelo no está seguro, y un candidato va a revisión.

**Por qué la decisión no debe ser suya:** en otra nota, la primera versión descartó a un candidato porque su esposa usaba insulina. El médico que conoce al paciente lo nota de inmediato; el asistente solo ve lo escrito. Por eso muestra la frase y no decide.

## Privacidad

- **Se oculta en el equipo, antes de todo:** nombres, teléfonos, correos y RUT.
- **Hay una segunda revisión** antes de cada envío y de cada salida. Si encuentra un dato personal, la nota no se envía.
- **Si el modelo que oculta nombres no carga, no se evalúa ninguna nota.**
- **Qué sale del equipo:** la nota sin datos personales y los criterios, a Typesafe (Jev). A OpenAI, solo el texto de los criterios.
- **Con pacientes reales** haría falta un contrato con el proveedor y la aprobación del responsable de privacidad.

## Costo

| Uso | Costo |
|---|---|
| Evaluar una nota con Jev | USD 0,00023 (unos USD 0,23 por cada 1.000) |
| Pasar los criterios de un estudio a un archivo, una vez | cerca de USD 0,001 |
| Ocultar los nombres, en el equipo | USD 0 |

Sin pagar se puede repetir la evaluación con las respuestas guardadas, pero no evaluar notas nuevas. La alternativa local (GLiDE-0.8B) acertó 5 de las 12 notas difíciles, frente a 10 de Jev.

## Límites

- **Las notas son inventadas.** Muestran dónde falla, no cómo le iría en un hospital.
- **Son pocas.** Con 23 aciertos en 28 notas, el acierto real podría estar entre el 64 % y el 92 %.
- **Hacen falta notas nuevas** para medir la versión actual, porque ya se corrigió mirando estas.
- **Depende de un servicio externo** para evaluar notas nuevas.
- **El modelo puede equivocarse con una probabilidad alta,** y ahí nada lo frena.

## Uso de IA

Trabajé con **Claude Code** en todo el proyecto. Escribió el código, las pruebas y la documentación; yo elegí el problema, propuse el enfoque, tomé las decisiones y aprobé los archivos de estudio.

| Parte | Qué hizo la IA | Qué decidí o corregí |
|---|---|---|
| Diseño | Buscó modelos y redactó la especificación | Propuse el modelo de decisión, ocultar los datos en el equipo y que sirviera para otros estudios |
| Notas agregadas | Las escribió. Las 38 de evaluación, en sesiones que no veían el código | Aprobé cómo etiquetarlas. **No las revisé una por una** |
| Errores | Ajustó las reglas hasta acertar 28 de 28 | Advertí que era sobreajuste y que las reglas quizá sobraban. Al medirlo, se confirmó y cambié el diseño |
| Archivo del estudio | Un modelo proponía borradores que perdían 3 candidatos | Sospeché de las instrucciones. Al reescribirlas bajó a 0, aunque otra corrida volvió a fallar: por eso importa que lo apruebe una persona |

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
