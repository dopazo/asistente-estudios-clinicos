# Asistente de tamizaje para estudios clínicos

Lee una nota clínica, la compara con los criterios de un estudio definido en un archivo y clasifica a la persona como **posible candidato**, **no candidato** o **revisar**. Cada criterio lleva la cita literal de la nota que lo respalda. Si la persona podría calificar, genera un aviso de 60 palabras o menos para el médico tratante. La decisión siempre es de las personas.

Todos los datos son ficticios. El estudio EST-01 es un ejemplo del desafío, no un protocolo real.

> **Estado (19-12-2026):** fases 0 a 4 listas, según la [spec](docs/spec-asistente-estudios.md): motor con reglas, CLI, notas difíciles propias, enmascarador de nombres con DeTars-PII y modelo de decisión Jev (Typesafe, en la nube), integrado en `tamizaje procesar` con respaldo a solo reglas. La evaluación principal con las 28 notas de prueba aún no se ejecuta, y la API llega en las fases siguientes. El diagrama del flujo está en [docs/arquitectura.html](docs/arquitectura.html).

## Uso

Requiere [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run tamizaje estudio validar EST-01
uv run tamizaje estudio aprobar EST-01          # lo hace la persona responsable del estudio
uv run --env-file .env tamizaje procesar --estudio EST-01 --nota NOTA-003     # con Jev; necesita TYPESAFE_API_KEY en .env
uv run --env-file .env tamizaje procesar --estudio EST-01 --todas
uv run tamizaje procesar --estudio EST-01 --todas --solo-reglas              # sin modelo: no envía nada afuera y funciona sin internet
uv run tamizaje evaluar --estudio EST-01 --conjunto oficial
uv run tamizaje registrar PAC-303 visto --estudio EST-01
uv run --env-file .env tamizaje experimento exp-01 --modelo glide-0.8b|d1-2b|medgemma2-4b|jev   # los modelos necesitan dependencias extra: ver la spec, sección 8
uv run pytest
```

El motor rechaza un archivo de estudio en borrador, con pendientes o modificado después de aprobarse.

## Cómo funciona

1. **Archivo del estudio** (`estudios/EST-01.yaml`): cada criterio declara una clase de verificación (`rango_numerico`, `antiguedad`, `presencia` o `abierto`), sus términos, límites y ejemplos. El código no nombra ningún criterio de EST-01: todo lo específico está en el archivo.
2. **Datos personales:** correos, teléfonos y RUT se detectan con expresiones regulares, sin validar el dígito verificador. Los nombres se detectan con DeTars-PII, un modelo local que corre en CPU, más una heurística de mayúsculas como segunda red. Se eligió entre tres modelos porque no filtró ningún nombre ni tapó texto clínico ([comparación](experimentos/enmascarador/resultado.md)). Una última barrera revisa toda salida.
3. **Oraciones numeradas:** la cita se copia por posición desde la nota enmascarada, así que es literal por construcción y no trae datos personales.
4. **Reglas por clase:** negaciones, números, fechas como intervalos y listas de medicamentos. Si una lectura es dudosa, queda en «sin información» y el caso pasa a revisión.
5. **Modelo de decisión:** Jev, en la nube, responde preguntas cerradas por criterio («¿qué oración lo demuestra?», «¿qué dice la nota?») con una probabilidad. No escribe texto, así que no puede inventar una cita. Si el modelo supera el umbral y discrepa de una regla dudosa, gana el modelo; ante una regla firme, gana la regla. Si no hay clave, no hay conexión, el servicio falla o tarda más de 60 s, la nota se evalúa con solo reglas y la ficha dice `reglas_respaldo`.
6. **Resultado (R4):** si un criterio descarta, el resultado es no candidato; si falta alguno, revisar; si no, posible candidato.
7. **Códigos de la Norma Técnica N°231:** el sexo biológico y el tipo de identificador se traducen con las listas oficiales. El diagnóstico se codifica con CIE-10 (E11).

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

**Cautela:** las correcciones del prompt y de la fusión se hallaron mirando estas 12 notas, así que estas cifras están infladas. La medición principal será con las 28 notas de prueba, aún no ejecutada.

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
- **Costo y servicio externo:** Jev cuesta unos USD 0,00022 por nota (cobra por token de entrada; la salida es gratis). Es un servicio externo y pagado: sin conexión o clave el asistente baja a solo reglas. Quien necesite funcionar sin servicios pagados puede usar GLiDE-0.8B local, sin costo y con peor resultado.
- **El modelo suma en los criterios, no todavía en el resultado por nota:** S3 acierta 4 de 12 resultados con los modelos locales, igual que las reglas. Con estas notas difíciles el asistente local manda todas a revisión y no identifica ningún candidato: basta un criterio sin confirmar para que la nota quede en revisión.
- **Seguridad:** ningún candidato perdido con S3. El modelo solo sí los pierde (hasta 2 con d1-2B), por eso se usa junto con las reglas.
- **MedGemma 2 4B** (6,6 GB, generativo médico vía Ollama), probado como otro enfoque: solo, acierta el 92,9 % de los criterios de ajuste, con ECE 0,028. Pero cuando un dato no se menciona responde «la nota dice que no» en vez de «no lo dice», y convierte casos de revisión en posibles candidatos. Por eso se descartó. Gemini Decision 2 queda como comparación opcional.

## Privacidad y costo

- A Jev solo llega texto enmascarado: DeTars-PII, una heurística de mayúsculas y regex para teléfonos, correos y RUT. Antes de cada solicitud, `modelo_nube.revisar_solicitud` la bloquea si detecta un dato personal.
- Typesafe declara que no entrena con las solicitudes de sus clientes. Con pacientes reales haría falta un contrato y la aprobación del responsable de privacidad (existe además ZDR enterprise).
- La clave va en `.env` (`TYPESAFE_API_KEY`) y se carga con `uv run --env-file .env`.
- Costo: unos USD 0,00022 por nota (USD 0,042 por millón de tokens de entrada; la salida es gratis). Tiempo: 1,2 s por nota.
- `--solo-reglas` no envía nada afuera y funciona sin internet.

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
- La decisión final es de las personas: el asistente solo ve lo escrito y puede equivocarse con confianza.

## Qué falta medir

Las 60 notas oficiales salen de una plantilla: sirven para comprobar los criterios de aceptación, no para medir calidad. La evaluación principal usa las 28 notas difíciles de prueba, escritas aparte y que aún no se ejecutan: se congelarán motor, archivo del estudio, prompt y modelo antes de correrlas.
