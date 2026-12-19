# Asistente de tamizaje para estudios clínicos

Lee una nota clínica, la compara con los criterios de un estudio definido en un archivo y clasifica a la persona como **posible candidato**, **no candidato** o **revisar**. Cada criterio lleva la cita literal de la nota que lo respalda. Si la persona podría calificar, genera un aviso de 60 palabras o menos para el médico tratante. La decisión siempre es de las personas.

Todos los datos son ficticios. El estudio EST-01 es un ejemplo del desafío, no un protocolo real.

> **Estado (18-12-2026):** fases 0 a 3 listas y fase 4 en curso, según la [spec](docs/spec-asistente-estudios.md): motor con reglas, CLI, notas difíciles propias, enmascarador de nombres con DeTars-PII y modelo de decisión elegido (GLiDE-0.8B). Falta integrar GLiDE en `tamizaje procesar`, que hoy usa solo reglas; el plan B con MedGemma 2 está en curso. La evaluación principal con las notas de prueba aún no se ejecuta, y la API llega en las fases siguientes. El diagrama del flujo está en [docs/arquitectura.html](docs/arquitectura.html).

## Uso

Requiere [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run tamizaje estudio validar EST-01
uv run tamizaje estudio aprobar EST-01          # lo hace la persona responsable del estudio
uv run tamizaje procesar --estudio EST-01 --nota NOTA-003 --solo-reglas
uv run tamizaje procesar --estudio EST-01 --todas --solo-reglas
uv run tamizaje evaluar --estudio EST-01 --conjunto oficial
uv run tamizaje registrar PAC-303 visto --estudio EST-01
uv run tamizaje experimento exp-01 --modelo glide-0.8b|d1-2b|medgemma2-4b|jev   # los modelos necesitan dependencias extra: ver la spec, sección 8
uv run pytest
```

El motor rechaza un archivo de estudio en borrador, con pendientes o modificado después de aprobarse.

## Cómo funciona

1. **Archivo del estudio** (`estudios/EST-01.yaml`): cada criterio declara una clase de verificación (`rango_numerico`, `antiguedad`, `presencia` o `abierto`), sus términos, límites y ejemplos. El código no nombra ningún criterio de EST-01: todo lo específico está en el archivo.
2. **Datos personales:** correos, teléfonos y RUT se detectan con expresiones regulares, sin validar el dígito verificador. Los nombres se detectan con DeTars-PII, un modelo local que corre en CPU, más una heurística de mayúsculas como segunda red. Se eligió entre tres modelos porque no filtró ningún nombre ni tapó texto clínico ([comparación](experimentos/enmascarador/resultado.md)). Una última barrera revisa toda salida.
3. **Oraciones numeradas:** la cita se copia por posición desde la nota enmascarada, así que es literal por construcción y no trae datos personales.
4. **Reglas por clase:** negaciones, números, fechas como intervalos y listas de medicamentos. Si una lectura es dudosa, queda en «sin información» y el caso pasa a revisión.
5. **Resultado (R4):** si un criterio descarta, el resultado es no candidato; si falta alguno, revisar; si no, posible candidato.
6. **Códigos de la Norma Técnica N°231:** el sexo biológico y el tipo de identificador se traducen con las listas oficiales. El diagnóstico se codifica con CIE-10 (E11).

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

| | GLiDE-0.8B (elegido) | d1-2B | Jev (nube, comparación) |
|---|---|---|---|
| Peso | 1,5 GB | 3,9 GB | — |
| Segundos por nota (media) | 2,18 | 2,59 | 1,54 |
| Candidatos perdidos con S3 | 0 | 0 | 0 |
| Criterios acertados, S2 → S3 | 65 → 75 de 84 | 65 → 74 de 84 | 65 → 77 de 84 |
| Modelo solo: acierto en criterios | 83,3 % | 85,7 % | 94,0 % |
| ECE del modelo solo | 0,050 | 0,086 | 0,009 |
| Costo por nota | USD 0 | USD 0 | USD 0,00015 |

- **Elección:** los dos modelos locales cumplen la regla (rápidos, sin perder candidatos y con 80 % de acierto o más). Se elige GLiDE-0.8B por ser el más liviano: con 12 notas las diferencias de acierto son azar, y el peso decide dónde puede correr el asistente sin enviar notas afuera.
- **Jev** acierta más, pero es un servicio externo y pagado, y solo recibe texto enmascarado. Se usa como referencia, no como modelo del asistente.
- **El modelo suma en los criterios, no todavía en el resultado por nota:** S3 acierta 4 de 12 resultados con los modelos locales, igual que las reglas. Con estas notas difíciles el asistente local manda todas a revisión y no identifica ningún candidato: basta un criterio sin confirmar para que la nota quede en revisión.
- **Seguridad:** ningún candidato perdido con S3. El modelo solo sí los pierde (hasta 2 con d1-2B), por eso se usa junto con las reglas.
- **MedGemma 2 4B** (6,6 GB, generativo médico vía Ollama), probado como otro enfoque: solo, acierta el 92,9 % de los criterios de ajuste, con ECE 0,028. Pero cuando un dato no se menciona responde «la nota dice que no» en vez de «no lo dice», y convierte casos de revisión en posibles candidatos. Por eso no se usa.

## Resultado del enmascarador de nombres (72 notas, 12 nombres)

| Modelo | Nombres filtrados | Caracteres de más |
|---|---|---|
| **DeTars-PII (elegido)** | **0** | **0** |
| GLiNER2-PII | 1 | 258 |
| BSC MEDDOCAN | 0 | 31 |

Detalle en [experimentos/enmascarador](experimentos/enmascarador/resultado.md). Con 12 nombres, cero filtraciones no garantiza cero en notas reales.

## Qué falta medir

Las 60 notas oficiales salen de una plantilla: sirven para comprobar los criterios de aceptación, no para medir calidad. La evaluación principal usa las 28 notas difíciles de prueba, escritas aparte y que aún no se ejecutan: se congelarán motor, archivo del estudio y modelo antes de correrlas.
