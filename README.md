# Asistente de tamizaje para estudios clínicos

Lee una nota clínica, la compara con los criterios de un estudio y la clasifica como **posible candidato**, **no candidato** o **revisar**, con la cita literal que respalda cada criterio. Si la persona podría calificar, genera un aviso de 60 palabras o menos para el médico tratante. La decisión siempre es de las personas.

Todos los datos son ficticios. EST-01, el estudio de diabetes tipo 2 que entrega el desafío, no es un protocolo real.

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

En este documento: [notas](#con-qué-notas-se-prueba) · [probarlo](#probarlo-sin-clave) · [usarlo](#usarlo-con-un-estudio) · [decisiones](#decisiones) · [resultados](#resultados) · [errores](#tres-errores-explicados) · [privacidad](#privacidad) · [costo](#costo) · [límites](#límites) · [uso de IA](#uso-de-ia). También hay un [diagrama interactivo](docs/arquitectura.html) (se descarga y se abre en el navegador) y la [spec](docs/spec-asistente-estudios.md).

## Con qué notas se prueba

El desafío entrega 60 notas, 30 de ellas con la respuesta correcta. Todas siguen la misma plantilla, y unas reglas simples aciertan las 30, así que no muestran cómo le iría al asistente con notas escritas de otra forma. Por eso se agregaron **50 notas propias, más difíciles** ([`datos_dificiles/`](datos_dificiles) y [`estudios_ficticios/`](estudios_ficticios)), también ficticias, escritas con IA ([detalle](#uso-de-ia)) y con su respuesta correcta. Traen, por ejemplo, edades abreviadas («41a»), insulina que usa un familiar o fechas incompletas.

| Notas | Cantidad | Origen | Para qué | `--conjunto` |
|---|---|---|---|---|
| `NOTA-…` | 60 (30 con respuesta) | El desafío | Comprobar los criterios de aceptación | `oficial` |
| `AJU-…` | 12 | Propias, para EST-01 | Desarrollar y corregir el asistente | `ajuste` |
| `PRU-…` | 28 | Propias, para EST-01 | Evaluarlo con notas que no se habían visto | `prueba` |
| `E2P-…` | 10 | Propias, para EST-02 | Ver si sirve para otro estudio | `prueba` |

**EST-02** es un segundo estudio ficticio, de enfermedad renal crónica, escrito para este proyecto. No viene en el desafío.

## Probarlo sin clave

Requiere [uv](https://docs.astral.sh/uv/). El asistente consulta a un modelo en la nube (Jev) que necesita una clave de API. El repositorio trae guardadas sus respuestas reales para las notas de la tabla, así que se puede probar sin clave ni costo:

```bash
uv sync
uv run tamizaje procesar --estudio EST-01 --todas --guardadas        # las 60 notas del desafío
uv run tamizaje evaluar --estudio EST-01 --conjunto oficial          # aciertos en las 30 notas del desafío con respuesta
uv run tamizaje evaluar --estudio EST-01 --conjunto prueba           # aciertos en las 28 notas propias de prueba
uv run tamizaje evaluar --estudio EST-02 --conjunto prueba           # aciertos en las 10 notas del segundo estudio
uv run pytest                                                        # pruebas automáticas del código
```

La primera ejecución descarga de Hugging Face el modelo local que oculta los nombres; después no necesita conexión. Tarda entre 1,4 y 4 s por nota en CPU, según el equipo.

## Usarlo con un estudio

Para notas o estudios nuevos, copie `.env.example` como `.env` y complete las claves. El comando las lee solo.

| Qué | Dónde | Quién lo escribe |
|---|---|---|
| Criterios en texto libre | `estudios/<ID>/criterios.md` | El equipo científico |
| Archivo estructurado del estudio | `estudios/<ID>/estudio.yaml` | Un modelo propone el borrador; una persona lo revisa y aprueba |
| Notas a evaluar | `notas/notas_clinicas.csv`, u otro CSV con `--notas` | El sistema clínico |
| Fichas, avisos, datos faltantes y registro | `resultados/` (no se sube al repositorio) | El asistente |

```bash
# 0. Dejar los criterios en estudios/EST-03/criterios.md
uv run tamizaje estudio estructurar EST-03                   # 1. propone estudio.yaml, en borrador
uv run tamizaje estudio validar EST-03                       # 2. una persona resuelve los pendientes y valida
uv run tamizaje estudio aprobar EST-03                       # 3. lo aprueba la persona responsable
uv run tamizaje procesar --estudio EST-03 --todas            # 4. evalúa las notas (o --nota NOTA-003)
uv run tamizaje registrar PAC-303 visto --estudio EST-03     # 5. visto, acepta_evaluar o descarta
```

- El motor rechaza un estudio en borrador, con pendientes o modificado después de aprobarse.
- Una nota que no se pudo evaluar queda en `resultados/notas_sin_evaluar_<ID>.csv`, para que la revise una persona.
- El CSV va en UTF-8 con las columnas `nota_id,paciente_id,tipo_identificador,sexo_biologico_codigo,medico_id,texto`. Los códigos siguen la Norma Técnica N°231.
- `03_estudios_clinicos/` guarda los datos originales del desafío y no se modifica.

## Decisiones

El recorrido de una nota: ocultar datos personales → numerar las oraciones → preguntar al modelo por cada criterio → aplicar el umbral → resultado, ficha y aviso.

| Decisión | Por qué | Alternativa descartada |
|---|---|---|
| **Un modelo de decisión (Jev, de Typesafe)** responde preguntas cerradas: qué oración lo demuestra y qué dice, con una probabilidad | No redacta, así que no puede inventar una cita: el código copia la oración elegida | Un modelo generativo; modelos locales, que acertaron menos ([comparación](experimentos/exp-01/resultado.md)) |
| **Umbral por estudio:** la respuesta vale si su probabilidad llega a 0,80, o a 0,90 si deja fuera a la persona; si no, el criterio queda «sin información» | Ante la duda, «revisar» (R5). Un descarte no lo vuelve a mirar nadie, así que exige más seguridad | Aceptar siempre la respuesta más probable |
| **El código lee números y fechas** en la oración que eligió el modelo | Comparar 7,4 con 7,5 es aritmética, y una fecha que cruza el límite no se adivina | Que el modelo decida también los límites |
| **Las reglas escritas a mano no deciden.** Eran la primera versión: buscaban términos, negaciones, números y fechas | Solas no detectan ningún candidato en las notas propias, y combinadas con el modelo hicieron perder uno | Reglas y modelo juntos; reglas como respaldo sin conexión |
| **El estudio es un archivo YAML** con aprobación y hash | El equipo científico cambia criterios sin tocar código, y cada ficha indica con qué versión se evaluó | Criterios escritos en el código |

El diagnóstico se codifica con CIE-10 (E11), y el sexo biológico y el tipo de identificador, con las listas de la Norma N°231.

## Resultados

**Métrica principal: candidatos perdidos**, porque un candidato nunca puede quedar como «no candidato» (R5). Le sigue «revisar» → candidato, que da por resuelto un dato que falta. El costo se mide en revisiones evitables: personas que van a «revisar» aunque la nota alcanzaba para decidir. No se usa la exactitud por criterio como métrica principal: con exclusiones poco frecuentes, responder siempre «no» acierta casi todo.

### Asistente actual frente a la regla de palabras clave

«Palabras clave» es la regla simple que pide el desafío: busca los términos del estudio y una negación delante. «Solo reglas» es la primera versión del asistente, sin modelo.

| | Del desafío, EST-01 (30) | Propias de prueba, EST-01 (28) | Propias de prueba, EST-02 (10) |
|---|---|---|---|
| **Asistente:** resultados correctos | **30/30** | **25/28** | **8/10** |
| **Asistente:** candidatos perdidos | **0** | **0** | **0** |
| **Asistente:** «revisar» → candidato | **0** | **0** | **0** |
| **Asistente:** revisiones evitables | 0 | 3 | 2 |
| Palabras clave: resultados correctos | 15/30 | 12/28 | 2/10 |
| Palabras clave: candidatos perdidos | 5 | 5 | 3 |
| Solo reglas: resultados correctos | 30/30 | 14/28 | 3/10 |

**Las cifras de las notas propias son optimistas:** el asistente se corrigió después de ver sus errores en ellas. En las 12 de ajuste acierta 10. La medición sin ese sesgo es la siguiente.

### La medición ciega

Una medición es ciega si quien construye el sistema no ha visto las notas. Las de prueba cubren abreviaturas, negaciones, números engañosos, fechas, datos de otra persona, datos faltantes y datos personales. Ni el autor ni la sesión de IA que programaba las leyeron antes de la corrida. El sistema se congeló con la hipótesis ya escrita, y cada conjunto se corrió **una sola vez**, con la versión de ese momento.

| Corrida única | Correctos | Candidatos perdidos | «Revisar» → candidato | Palabras clave |
|---|---|---|---|---|
| EST-01, 28 notas ([detalle](experimentos/exp-02/resultado.md)) | **23/28** | 1 | 0 | 12/28 |
| EST-02, 10 notas ([detalle](experimentos/exp-02/resultado-EST-02.md)) | **6/10** | 0 | 1 | 2/10 |

Con 28 notas, el intervalo de confianza del 95 % va del 64 % al 92 %. EST-02 corrió sin cambiar el código, pero no cumplió la meta fijada antes (7 de 10 y ningún error peligroso).

Esas corridas mostraron tres errores peligrosos, y cada uno llevó a un cambio de diseño:

| Nota | Qué pasó | Cambio |
|---|---|---|
| PRU-02 | «Su señora, usuaria de insulina»: una regla se la atribuyó al paciente y se perdió un candidato, aunque el modelo había respondido bien | Las reglas ya no deciden |
| PRU-15 | «HbA1c del 18 de noviembre»: el código leyó 18 % y descartó a alguien que debía ir a revisión | El lector ignora la fecha del examen |
| E2P-10 | «Junio de 2026» puede caer antes o después del límite, y el modelo lo dio por resuelto | Una fecha que cruza el límite va siempre a revisión |

El detalle por criterio y la curva de umbrales están en [umbrales y errores](experimentos/exp-02/umbrales-y-errores.md).

## Tres errores explicados

Son errores del asistente actual en las notas propias; en las 30 del desafío no tiene ninguno. Los tres mandan a revisión a alguien que no lo necesitaba: cuestan tiempo, pero nadie queda descartado por error.

1. **PRU-11: no lee la edad en «41a».** Embarazo solo aplica hasta los 50 años, y el código no reconoce esa abreviatura. El criterio queda «sin información», y una paciente embarazada, que debía salir «no candidato», va a revisión. Pasa algo parecido cuando la nota trae el año de nacimiento.
2. **E2P-07: confunde «AINE» con el nombre de una persona.** El enmascarador lo tapa, y la última barrera bloquea el envío porque la palabra también está en los criterios del estudio. La nota queda sin evaluar.
3. **AJU-08: duda porque la insulina es de la madre.** La nota dice «madre usuaria de insulina», y la lista de medicamentos del paciente no la incluye. El modelo responde «sin dato» con 0,57, y un candidato queda en revisión. Bajar el umbral no lo arregla: la respuesta elegida no es la correcta.

**Por qué la decisión no debe ser suya:** el modelo puede equivocarse con una probabilidad alta, y ahí el umbral no lo frena. Además, solo ve lo escrito. En PRU-02 bastaba conocer al paciente para saber que la insulina era de su esposa. Por eso el asistente avisa y muestra la frase, y el médico decide.

## Privacidad

- **Se oculta antes de procesar:** correos, teléfonos y RUT con expresiones regulares; nombres con DeTars-PII, un modelo local, más una heurística de mayúsculas. En 72 notas con 12 nombres no se filtró ninguno ([comparación](experimentos/enmascarador/resultado.md)), lo que no garantiza cero en notas reales.
- **Si ese modelo no carga, no se evalúa ninguna nota.**
- **Última barrera:** antes de cada envío y de cada salida se busca de nuevo cualquier dato personal. Si aparece en una solicitud, no se envía.
- **Qué sale del equipo:** a Typesafe, la nota enmascarada y los criterios. A OpenAI, solo el texto de los criterios, al estructurar un estudio.
- **Antes de usarlo con pacientes reales** haría falta un contrato con el proveedor y la aprobación del responsable de privacidad. Typesafe declara que no entrena con las solicitudes de sus clientes.

## Costo

| Uso | Servicio | Costo |
|---|---|---|
| Evaluar una nota | Jev | USD 0,00023 (unos USD 0,23 por cada 1.000 notas) |
| Estructurar un estudio, una vez | GPT-6 Luna | cerca de USD 0,001 |
| Ocultar nombres | DeTars-PII, local | USD 0 |

**Sin servicios pagados** funcionan las respuestas guardadas y la evaluación, pero no las notas nuevas. La mejor alternativa local probada, GLiDE-0.8B, acertó 5 de las 12 notas de ajuste, frente a 10 de 12 de Jev.

## Límites

- **Las notas son inventadas:** muestran fallas ante dificultades conocidas, no el rendimiento en un hospital.
- **Ya no quedan notas sin ver.** Para medir el asistente actual sin sesgo hacen falta notas nuevas, escritas aparte.
- **Depende de un servicio externo:** sin conexión o sin clave no evalúa notas nuevas.
- **El borrador del estudio puede traer errores graves.** En una corrida, GPT-6 Luna acertó 152 de 154 campos y aun así habría hecho perder 3 candidatos ([exp-03](experimentos/exp-03/resultado.md)). Por eso lo aprueba una persona.

## Uso de IA

Se trabajó con **Claude Code** en todo el proyecto. El autor eligió el problema, tomó las decisiones y aprobó los archivos de estudio.

| Parte | Qué hizo la IA | Qué decidió o corrigió el autor |
|---|---|---|
| Diseño y spec | Buscó modelos y enmascaradores, y redactó la spec | Propuso usar un modelo de decisión con enmascarado local, un motor que sirva para otros estudios y un umbral visible |
| Código y pruebas | Los escribió | Pidió quitar la API, el respaldo con reglas y el código que no se usaba |
| Notas propias | Sesiones aparte, sin ver el código, escribieron y revisaron las 38 de prueba (28 de EST-01 y 10 de EST-02) y sus etiquetas | Aprobó las convenciones de etiquetado. **No revisó las notas una por una** |
| Análisis de errores | Tras la prueba ciega, parchó las reglas hasta llegar a 28/28 | Advirtió que era sobreajuste y que las reglas quizá sobraban. La medición lo confirmó, y se cambió el diseño |
| Borrador de estudios | GPT-6 Luna perdía 3 candidatos | Sospechó del prompt; al reescribirlo, bajó a 0 en esa corrida |

Dentro del producto hay tres modelos: Jev decide los criterios, DeTars-PII oculta los nombres y GPT-6 Luna propone el borrador de un estudio.

## Carpetas

| Carpeta | Contenido |
|---|---|
| `src/tamizaje/` | El asistente y la evaluación |
| `estudios/`, `notas/` | Lo que se usa: estudios, notas y respuestas guardadas |
| `datos_dificiles/`, `estudios_ficticios/` | Notas propias de EST-01 (ajuste y prueba) y de EST-02, con su respuesta correcta |
| `experimentos/` | Hipótesis, corridas y resultados, incluidos los que fallaron |
| `scripts/`, `tests/`, `docs/` | Mediciones, pruebas, spec y diagrama |

Para repetir un experimento con el modelo en vivo: `uv run tamizaje experimento --help`.
