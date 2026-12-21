# Asistente de tamizaje para estudios clínicos

**Estado:** aprobada por el autor el 17-12-2026 · **Entrega:** hasta el 22-12-2026 · **Diagrama del flujo:** [arquitectura.html](arquitectura.html)

## 1. Objetivo

Un asistente que lee una nota clínica, revisa los criterios de **un estudio definido en un archivo** y clasifica a la persona como «posible candidato», «no candidato» o «revisar». Cada criterio lleva la cita literal que lo respalda y, si decidió el modelo, su probabilidad. Si la persona podría calificar, genera un aviso de 60 palabras o menos para el médico.

- **Genérico:** el motor no conoce ningún estudio; todo sale del archivo del estudio. EST-01 (diabetes tipo 2) es el caso medido y EST-02, un segundo estudio ficticio, prueba el motor con otro estudio: corre sin cambios de código, pero no cumplió la regla fijada (6/10 y un «revisar» → candidato).
- **Notas en el equipo; al modelo solo texto enmascarado:** las notas originales no salen del equipo. El modelo de decisión es Jev, de Typesafe, en la nube: recibe únicamente texto enmascarado y tiene un costo por nota muy bajo. Sin clave de Jev no se evalúa (decisión del 21-12: las reglas solas no bastan como respaldo). Los modelos locales (GLiDE-0.8B, d1-2B) quedan como alternativas probadas, sin costo y con peor resultado.
- **La persona decide:** el equipo científico aprueba el archivo del estudio y el médico decide sobre cada paciente.

| Parte | Hace | No hace |
|---|---|---|
| Enmascarador | Oculta datos personales antes de todo, en el equipo | Enviar texto sin enmascarar |
| Reglas | Encuentran términos, negaciones y números conocidos | Interpretar lenguaje ambiguo |
| Modelo de decisión (Jev, en la nube) | Elige la oración de evidencia e interpreta el lenguaje | Escribir texto o comparar números |
| Código | Compara números y fechas, copia citas, aplica R4 | Adivinar |
| Persona | Aprueba el estudio y decide | |

**Por qué notas propias:** las 60 notas oficiales salen de una plantilla (51 oraciones distintas sin contar números) y unas regex escritas después de verlas aciertan las 210 etiquetas. Sirven para comprobar CA1–CA7, no para medir calidad.

## 2. Tipos

```python
Estado = Literal["cumple", "no_cumple", "sin_info", "no_aplica"]
Resultado = Literal["candidato", "no_candidato", "revisar"]

class CodigoN231(BaseModel):
    codigo: str        # tal como viene en la nota: "2"
    valor: str         # valor oficial de la lista: "Mujer"
    lista: str         # "sexo_biologico_v1.0.0"

class Oracion(BaseModel):
    id: str            # "O01"
    original: str      # nunca sale del equipo
    enmascarada: str   # lo que lee el modelo

class CriterioEvaluado(BaseModel):
    criterio: str      # id del archivo del estudio
    estado: Estado
    cita: str | None
    duda: bool = False # hay dato, pero no es concluyente
    origen: Literal["regla_firme", "acuerdo", "modelo", "desacuerdo", "sin_dato", "no_aplica"]
    probabilidad: float | None = None
    probabilidad_de: Literal["estado", "oracion"] | None = None
    valor: str | None = None   # valor o fecha leída: "7,6", "agosto de 2026"

class Ficha(BaseModel):
    estudio_id: str
    estudio_hash: str
    nota_id: str
    paciente_id: str   # PAC-###
    tipo_identificador: CodigoN231   # 7 · Número de Historia Clínica
    sexo_biologico: CodigoN231       # 2 · Mujer
    medico_id: str
    resultado: Resultado
    cie10: str | None
    criterios: list[CriterioEvaluado]
    datos_faltantes: list[str]
    lector: Literal["asistente", "reglas", "reglas_respaldo"]
    modelo: str | None
```

- En una exclusión, `cumple` significa que la exclusión se da. A las personas se les muestra «Usa insulina (excluye)».
- La probabilidad solo existe si decidió o confirmó el modelo. En criterios numéricos es la probabilidad de haber elegido la oración correcta, porque el valor lo compara el código.
- Un criterio dudoso se informa como `sin_info` (R2 no tiene otro valor) y `duda` conserva la diferencia.

**Códigos de la Norma Técnica N°231.** El sexo biológico y el tipo de identificador se traducen con las listas oficiales de `03_estudios_clinicos/codigos_n231/` (UTF-8 con BOM y separador `;`), no con valores escritos en el código. La ficha muestra código y valor oficial, por ejemplo «2 · Mujer (N°231)». Un código que no esté en su lista se informa como error de datos y no se adivina. Con sexo 3 (Intersexual), 93 (No informado) o 99 (Desconocido) no se puede saber si un criterio con `aplica_si` de sexo aplica, así que queda en `sin_info` (R5). El diagnóstico se codifica con CIE-10, como pide la norma.

## 3. Archivo del estudio

Una carpeta por estudio en `estudios/<ID>/`, con el texto libre (`criterios.md`) y el archivo estructurado (`estudio.yaml`). Cada criterio declara una **clase de verificación**, que define cómo lo leen las reglas y qué se le pregunta al modelo:

| Clase | Qué comprueba | En EST-01 |
|---|---|---|
| `rango_numerico` | Un valor junto a su término, dentro de un rango | Edad, HbA1c, VFG < 30 |
| `antiguedad` | Una condición con fecha anterior a un plazo | Diagnóstico hace 1 año o más |
| `presencia` | Si algo ocurre o no, con negaciones y ventana opcional | Embarazo, insulina, otro estudio |
| `abierto` | Lo que no calza en las anteriores; lo decide solo el modelo y nunca es firme | — |

```yaml
id: EST-01
fuente: {archivo: estudios/EST-01/criterios.md, sha256: "…"}
fecha_referencia: 2026-12-16
cie10: {E11: [diabetes mellitus tipo 2, DM2], E10: [diabetes mellitus tipo 1, DM1]}
umbrales: {general: 0.80, descarta: 0.90}
estado: aprobado
aprobacion: {rol: equipo científico, fecha: 2026-12-18, sha256: "…"}   # aquí aprueba el autor
pendientes: []

criterios:
  - id: edad
    tipo: inclusion
    nombre: Edad de 40 a 75 años      # en la ficha
    corto: edad                       # en el aviso, que tiene 60 palabras o menos
    texto_original: "Edad de 40 a 75 años."
    verificacion: {clase: rango_numerico, terminos: [años], numero_antes: true, minimo: 40, maximo: 75, incluye_limites: true}
    ejemplos: [{frase: "paciente de 58 años", estado: cumple}]

  - id: diagnostico
    tipo: inclusion
    texto_original: "Diabetes tipo 2 diagnosticada hace 1 año o más."
    verificacion: {clase: antiguedad, terminos: [diabetes mellitus tipo 2, diabetes tipo 2], minimo_meses: 12}
    sinonimos: [DM2, DM tipo 2]
    equivalentes: {no_cumple: [diabetes tipo 1, DM1]}
    ejemplos: [{frase: "diabetes mellitus tipo 2 diagnosticada en marzo de 2020", estado: cumple}]

  - id: hba1c
    tipo: inclusion
    texto_original: "HbA1c entre 7,5 % y 10,0 %."
    verificacion: {clase: rango_numerico, terminos: [HbA1c, hemoglobina glicosilada], unidad: "%", minimo: 7.5, maximo: 10.0, incluye_limites: true}
    sinonimos: [A1c, Hb glicada]
    ejemplos: [{frase: "HbA1c 8,4 %", estado: cumple}]

  - id: embarazo
    tipo: exclusion
    texto_original: "Embarazo. Si la persona es hombre o tiene más de 50 años, este criterio no aplica."
    aplica_si: {sexo_biologico: ["2"], edad_maxima: 50, edad_segun: edad}   # 2 = Mujer según la N°231
    verificacion: {clase: presencia, terminos: [embarazo, embarazada, gestación]}
    equivalentes: {no_cumple: [histerectomía, menopausia]}
    pregunta: ¿La paciente está embarazada actualmente?
    aclaraciones: [No cuentan los embarazos anteriores ni un atraso menstrual sin test.]

  - id: renal
    tipo: exclusion
    texto_original: "Insuficiencia renal grave (velocidad de filtración glomerular, VFG, menor de 30 mL/min)."
    verificacion: {clase: rango_numerico, terminos: [VFG, velocidad de filtración glomerular], unidad: mL/min, maximo: 30, incluye_limites: false}
    sinonimos: [TFG, VFGe]
    equivalentes: {cumple: [ERC etapa 4, ERC etapa 5, diálisis], no_cumple: [ERC etapa 1, ERC etapa 2, ERC etapa 3]}
    ejemplos: [{frase: "VFG estimada 72 mL/min", estado: no_cumple}]

  - id: insulina
    tipo: exclusion
    texto_original: "Uso de insulina."
    verificacion: {clase: presencia, terminos: [insulina], lista_de_medicamentos: true}
    sinonimos: [glargina, Lantus, NPH, detemir]
    pregunta: ¿El paciente usa insulina actualmente?
    aclaraciones: [No cuentan la insulina de familiares, la suspendida ni la solo propuesta.]
    ejemplos: [{frase: "No usa insulina", estado: no_cumple}, {frase: "sin insulina", estado: no_cumple}]

  - id: otro_estudio
    tipo: exclusion
    texto_original: "Participación en otro estudio clínico en los últimos 6 meses."
    verificacion: {clase: presencia, terminos: [estudio clínico, ensayo clínico, estudio, ensayo], ventana_meses: 6}
    no_cuentan: [estudio del sueño, estudio de imágenes]
    contexto: [particip, ingres, enrol]   # «estudio» solo cuenta si se habla de participar en él
    pregunta: ¿El paciente participa o participó en otro estudio clínico en los últimos 6 meses?
    aclaraciones: [No cuenta si fue invitado, pero no ingresó.]
    ejemplos: [{frase: "No participa en otros estudios clínicos", estado: no_cumple}]
```

- **Fragmento:** el archivo completo está en `estudios/EST-01/estudio.yaml`; todos los criterios llevan `nombre` y `corto`.
- **Origen de los campos:** límites, unidades, ventanas y `aplica_si` salen del texto; `ejemplos`, de «Cómo suelen aparecer en una nota», con el estado que asigna una persona. `sinonimos`, `equivalentes`, `no_cuentan`, `contexto` y `aclaraciones` los agrega una persona, porque el texto no dice «Lantus» ni «ERC etapa 4».
- **Validación:** `tamizaje estudio validar` revisa el esquema, que cada `texto_original` esté literal en el texto de los criterios y que cada ejemplo dé su estado esperado con las reglas.
- **Aprobación:** el motor rechaza un archivo en `borrador` o con `pendientes`. El `sha256` se calcula sin `estado` ni `aprobacion`; si el contenido cambia, hay que aprobar de nuevo. Cada ficha guarda el hash usado.

### Del texto al archivo

`tamizaje estudio estructurar` envía el texto de los criterios a un modelo generativo (local o de un servicio externo: el texto no trae datos de pacientes) y pide un YAML con este esquema. El borrador pasa por la validación, anota en `pendientes` lo que el texto no resuelve y **solo una persona lo aprueba**: un error al estructurar un criterio afecta a todos los pacientes. Para EST-01 el archivo se escribe primero a mano; el borrador automático viene después.

## 4. Flujo por nota

1. **Enmascarar** (R6, CA3): regex para correo, teléfono y RUT (sin validar el dígito verificador); los nombres los detecta DeTars-PII, un modelo local, más una heurística de mayúsculas como segunda red (si el modelo no carga, queda solo la heurística y se avisa). No se ocultan edad, sexo ni fechas clínicas. Una última barrera revisa los textos de la ficha y del aviso (no los números ni los identificadores) y cada solicitud a un servicio externo.
2. **Numerar oraciones:** se divide por punto, salto de línea o punto y coma, sin cortar decimales ni abreviaturas.
3. **Leer, en paralelo:**
   - **Reglas:** un lector por clase, armado con los términos, sinónimos y ejemplos del archivo. Firme si la encontró un término o un equivalente del archivo sin señales de duda («meta», «previa», un familiar, un comparador, varios valores distintos); flexible si la encontró un sinónimo o hay duda. El modelo puede confirmar una lectura hallada por sinónimo (por ejemplo «Lantus» para insulina), pero no una lectura dudosa (varios valores, un comparador o una señal de duda): esa queda en `sin_info` con `duda`.
   - **Modelo de decisión:** por criterio, «¿qué oración lo demuestra?» (`O01`…`Onn`, `other`) y, en `presencia` y `abierto`, «¿qué dice la nota?» (por ejemplo `usa`, `no_usa`, `sin_dato`). Las opciones van en orden alfabético. En las clases numéricas, el código lee el valor junto a su término en la oración elegida.
4. **Decisión por criterio.** Desde el 19-12, en el asistente decide el modelo con los umbrales del estudio: si supera el umbral, vale su estado; si no, `sin_info` con duda. Es la fila «Nada» de la tabla siguiente, aplicada a todos los criterios. Las reglas no deciden, pero el código sigue leyendo el número o la fecha en la oración que elige el modelo, y la edad que usan los criterios con `aplica_si`. Si esa lectura es **indecidible** (una fecha parcial que cruza el límite, como «junio de 2026» ante el 16-06-2026), el criterio queda `sin_info` aunque el modelo supere el umbral: ninguna lectura de la nota lo decide (cambio del 19-12, tras EST-02). Motivo: en la prueba ciega (exp-02) las reglas no evitaron ningún error del modelo y una regla firme causó el único candidato perdido; en oficiales y ajuste, decidir solo con el modelo da lo mismo que la fusión. La tabla es el diseño anterior (S3), medido en exp-01 y exp-02:

   | Reglas | Modelo | Estado |
   |---|---|---|
   | X, firme | Cualquiera | X; se anota si no coincide |
   | X, flexible | X con probabilidad ≥ umbral | X |
   | X, flexible | Y (otro estado) con probabilidad ≥ umbral | Y |
   | X, flexible | Distinto bajo el umbral, sin dato o X bajo el umbral | `sin_info` con duda |
   | Nada | X con probabilidad ≥ umbral | X |
   | Nada | X bajo el umbral | `sin_info` con duda |
   | Nada | Sin dato | `sin_info` |

   El acuerdo con una regla flexible también exige el umbral: sin él, un modelo poco seguro podría confirmar una lectura dudosa. El umbral `descarta` (0,90) se usa si el estado dejaría fuera a la persona; `general` (0,80) en el resto. Están en el archivo del estudio: subirlos manda más casos a revisión y pierde menos candidatos.
5. **Resultado** (R4): si algún criterio descarta (inclusión `no_cumple` o exclusión `cumple`) → no candidato; si no, y falta alguno → revisar; si no → posible candidato. El descarte gana aunque falten datos.
6. **Salidas:** la ficha con la cita literal de cada criterio (se copia desde la oración enmascarada y se comprueba `cita in nota_enmascarada`: si la oración de evidencia trae un dato personal, la cita lo muestra como `[RUT]`, `[NOMBRE]`, etc.); el aviso, con plantilla y solo si el resultado es candidato o revisar sin descarte; `datos_faltantes.csv` para el equipo científico; y el registro de eventos del médico (`generado`, `visto`, `acepta_evaluar`, `descarta`, con motivo de una lista cerrada).

**Modo:** asistente (decide Jev con umbral). Sin clave de Jev, `procesar` no evalúa; si Jev no responde o la última barrera bloquea el envío, esa nota queda en `resultados/notas_sin_evaluar_<ID>.csv` para revisión manual. Hasta el 21-12 existían `--solo-reglas` y un respaldo automático a solo reglas (`reglas_respaldo`); se quitaron porque en las notas difíciles las reglas solas perdían candidatos y no detectaban ninguno. El motor conserva el modo de solo reglas como S2, el sistema de comparación de los experimentos.

## 5. Modelos de decisión

**Modelo de decisión.** Candidatos tomados del tablero [Decision Index](https://huggingface.co/spaces/multimodalart/jev-decision-index) (12-12-2026), que sirve para elegirlos pero no mide español ni notas clínicas. El orden de la tabla se armó por intuición y no decide nada:

| # | Modelo | Peso | Puntaje | ECE | Licencia |
|---|---|---|---|---|---|
| 1 | [Liquid d1-2B](https://huggingface.co/LiquidAI/d1-2B) | ~3,8 GB | 34,4 | 0,012 | LFM 1.0 |
| 2 | [GLiDE-0.8B](https://huggingface.co/fastino/GLiDE-0.8B) | 1,5 GB | 35,9 | 0,076 | Fastino Community |
| 3 | [Jev-Style 2B v4.2](https://huggingface.co/chaoliangUNSW/Jev-Style-2B-Decision-v4.2) | ~4,4 GB | 35,1 | 0,123 | Apache 2.0 |
| 4 | [Laya](https://github.com/NandhaKishorM/laya), motor nuevo | — | sin medir | sin medir | Apache 2.0 |
| 5 | [Jev-Style 0.8B v3](https://huggingface.co/chaoliangUNSW/Jev-Style-0.8B-Decision-v3) | 1,5 GB | 12,5 | 0,084 | Apache 2.0 |
| **Elegido** | [Jev 1.16](https://docs.typesafe.ai/models), vía la API de Typesafe | En la nube | — | — | Servicio pagado por uso |

Un modelo **cumple** si corre en 30 s o menos por nota, pasa CA1–CA6, no pierde candidatos en ajuste, no convierte ningún «revisar» en «posible candidato» (en las notas oficiales ni en las de ajuste: un dato que falta no se da por resuelto, R5) y, solo, acierta el 80 % de los criterios de ajuste. Entre los que cumplen, la elección la decide el resultado del asistente completo en ajuste (la regla original, «el más liviano», se reemplazó el 19-12: con v3 la brecha entre modelos pasó de 1 a 5 notas). Si ninguno cumple, se entrega solo con reglas.

**Decisión final (19-12): el modelo del asistente es Jev.** Funciona mejor. La regla de elección es el resultado del asistente completo en las notas de ajuste, sin perder candidatos y sin convertir ningún «revisar» en candidato. Con el prompt v3 y la fusión nueva (el modelo gana un desacuerdo con una regla dudosa si supera el umbral), Jev acierta 10 de 12 resultados y 82 de 84 criterios; GLiDE-0.8B, 5 de 12 y 76 de 84. Los dos tienen 0 candidatos perdidos, 0 «revisar» convertidos en candidato y 210/210 en las notas oficiales. Los modelos locales quedan como alternativas probadas (cifras en el [resultado](../experimentos/exp-01/resultado.md)). Las cifras están infladas, porque las correcciones se hallaron mirando esas 12 notas; la medición principal es la de las 28 notas de prueba (exp-02, fase 5).

**Resultado de exp-01:** cumplieron GLiDE-0.8B y d1-2B (el 18-12 se había elegido GLiDE por ser más liviano: 1,5 GB frente a 3,9 GB; ver la decisión final de arriba). Jev-Style 2B, Laya y Jev-Style 0.8B no se probaron ([resultado](../experimentos/exp-01/resultado.md)).

**Plan B: [MedGemma 2 4B](https://ollama.com/library/medgemma2)**, como otro enfoque, aunque GLiDE ya cumple. Es un modelo generativo médico (Gemma 4, 3-12-2026, 6,6 GB en Q4 vía Ollama) cuyo vocabulario clínico podría resolver abreviaturas y sinónimos donde fallan las reglas. No es un modelo de decisión, así que sus probabilidades se arman con otro método. El adaptador (`MedGemmaOllama`, en `modelo_local.py`) no usa salida estructurada: etiqueta las opciones con letras (un token cada una, porque `O01`…`O12` comparten el primer token), pide un solo token con temperatura 0 y renormaliza los `top_logprobs` de ese primer token entre las letras válidas. Guarda además la «masa válida», la probabilidad total que cayó en letras válidas: si es baja, el modelo no siguió el formato. Sirve sobre todo para saber si un generativo médico aporta algo distinto. Gemma 4 razona antes de responder, así que se pide sin razonamiento (`think: false`); si no, el primer token no es una letra. **Resultado** (exp-01): solo, acierta el 92,9 % de los criterios de ajuste, con ECE 0,028 y 7,6 s por nota, y cumple la regla formal. Pero cuando un dato no se menciona elige «la nota dice que no» en vez de «no lo dice», y convierte notas que deberían ir a revisión en posibles candidatos: 3 de las 30 oficiales y 3 de las 4 de ajuste que deberían quedar en revisión (R5). Por eso queda descartado. Falta leer sus términos de uso (Health AI Developer Foundations).

**Jev** (`jev-1.16.0`, versión con soporte garantizado hasta el 16-12-2028) es el modelo de decisión de Typesafe, en la nube y con el mismo formato de preguntas (System One). **Es el modelo del asistente.** Con el prompt v3 (`lector_decision.py`) acierta 10 de 12 notas de ajuste, con ECE 0,005 y 1,2 s por nota. Cuesta unos USD 0,00022 por nota: cobra por token de entrada (USD 0,042 por millón) y la salida es gratis.

**Privacidad.** A Jev solo llega texto enmascarado (DeTars-PII, heurística y regex), y `modelo_nube.revisar_solicitud` bloquea la solicitud si detecta un dato personal. Typesafe declara que no entrena con las solicitudes de sus clientes. Con pacientes reales haría falta un contrato y la aprobación del responsable de privacidad (existe además ZDR enterprise). La clave va en `.env` (`TYPESAFE_API_KEY`) y el comando `tamizaje` la carga solo (python-dotenv).

**Sin respaldo.** Sin clave no se evalúa. Con error del servicio o si tarda más de 60 s, se reintenta una vez; después la nota queda en `notas_sin_evaluar_<ID>.csv`.

**Costo y alternativa.** Hay un costo por nota, muy bajo, y una dependencia de un servicio externo y pagado. Quien necesite funcionar sin servicios pagados puede usar GLiDE-0.8B local, sin costo y con peor resultado (5 de 12).

**Opcional: [Gemini Decision 2](https://aistudio.google.com/docs/decisions-api)**, otra comparación en la nube con el mismo formato de preguntas, si se quiere una segunda referencia. Se usaría con las mismas condiciones que Jev: solo texto enmascarado.

**Enmascarador de nombres.** Se comparan [DeTars-PII](https://huggingface.co/DeTars/DeTars-PII-v1), [GLiNER2-PII](https://huggingface.co/fastino/gliner2-privacy-filter-PII-multi) y [BSC MEDDOCAN](https://huggingface.co/BSC-NLP4BIA/bsc-bio-ehr-es-meddocan): gana el que filtre cero nombres y, con empate, el que oculte menos texto de más. **Elegido: DeTars-PII** (fase 3), con la heurística de mayúsculas como segunda red.

Toda descarga se hace con aprobación del autor.

## 6. Datos propios

**EST-01, 40 notas difíciles:** 12 de ajuste (se miran al desarrollar) y 28 de prueba (no se miran hasta el final), en 7 categorías: abreviadas, negaciones, números engañosos, fechas, otra persona, dato faltante y datos personales en medio del texto. Prueba: 10 candidatos, 10 no candidatos y 8 por revisar, con al menos 3 casos de cada exclusión. Archivos: `notas.csv`, `etiquetas.csv`, `evidencia.csv` y `datos_personales.csv`.

| Nota | Dificultad | Resultado |
|---|---|---|
| AJU-01 | «DM2 dg 2019, A1c 8.4, TFG 72, s/insulina» | Candidato |
| AJU-02 | «ERC et. 4», sin VFG | No candidato |
| AJU-03 | «Se conversa sobre insulina, prefiere no iniciar» | Candidato |
| AJU-04 | «No ha dejado la Lantus» | No candidato |
| AJU-05 | «Meta de HbA1c < 7 %. Actual 8,9 %» | Candidato |
| AJU-06 | HbA1c 8,8 % en marzo y 7,1 % en noviembre | No candidato |
| AJU-07 | «Participó en un ensayo hasta agosto de este año» | No candidato |
| AJU-08 | «Madre usuaria de insulina»; el paciente usa metformina | Candidato |
| AJU-09 | «DM en control», sin tipo | Revisar |
| AJU-10 | HbA1c 7,2 % y 8,1 %, sin fecha | Revisar |
| AJU-11 | Nombre y teléfono en el texto; mujer de 41 años con atraso, sin test | Revisar |
| AJU-12 | Nombre de la hija y RUT; no menciona medicamentos | Revisar |

**EST-02, segundo estudio ficticio:** edad 45–80, enfermedad renal crónica hace 6 meses o más, VFG 30–59 (inclusión); diálisis o trasplante, embarazo, uso crónico de AINE y expectativa de vida menor a 1 año (`abierto`) (exclusión). La VFG tiene aquí el papel opuesto que en EST-01. Incluye su texto de criterios, su YAML y 10 notas de prueba (4, 3 y 3), evaluadas sin tocar el código.

**Para no hacerse trampa:** las notas de prueba y las de EST-02 se escriben en una sesión aparte que no ve el código, parten de una ficha con los valores verdaderos y el autor las revisa antes de ejecutar. Motor, archivo del estudio y modelo se congelan en un commit antes de la primera ejecución sobre la prueba, y esa es la que se informa.

### Convenciones de etiquetado

Aprobadas por el autor el 17-12-2026. Ante la duda, `sin_info` (R5); si los criterios no fijan un plazo, no se inventa uno.

| Criterio | Situación | Etiqueta |
|---|---|---|
| Edad | Solo año de nacimiento | Se calcula si todo el año da el mismo estado; si no, `sin_info` |
| Edad | 50 años exactos | El criterio de embarazo aplica |
| Diagnóstico | Fecha parcial («en 2025») | Intervalo: si cruza el 16-12-2025, `sin_info` |
| Diagnóstico | «De larga data», sin fecha | `sin_info` |
| Diagnóstico | «DM» sin tipo | `sin_info` |
| Diagnóstico | Diabetes tipo 1 | `no_cumple` |
| HbA1c | Varios valores con fecha | El más reciente |
| HbA1c | Varios sin fecha y con distinto estado | `sin_info` |
| HbA1c | Meta, pendiente o solo glicemia | `sin_info` |
| HbA1c | Valor antiguo | Se usa y la ficha muestra la fecha |
| Renal | ERC etapa 4 o 5, o diálisis | `cumple` |
| Renal | ERC etapa 1 a 3 | `no_cumple` |
| Renal | Solo creatinina | `sin_info`; no se calcula la VFG |
| Renal | VFG de 30 exacto | `no_cumple` |
| Insulina | Se inicia en este control | `cumple` |
| Insulina | Suspendida, sin importar hace cuánto | `no_cumple` |
| Insulina | Solo propuesta o rechazada | `no_cumple` si se ve el tratamiento actual; si no, `sin_info` |
| Insulina | Lista de medicamentos sin insulina | `no_cumple` |
| Insulina | Sin lista ni mención | `sin_info` |
| Embarazo | Histerectomía o menopausia | `no_cumple` |
| Embarazo | Embarazos anteriores o atraso sin test | `sin_info` |
| Embarazo | Sexo del texto contradice el código | `sin_info` |
| Embarazo | Código N°231 de sexo 3, 93 o 99 | `sin_info`: no se sabe si aplica |
| Embarazo | Mujer de 50 o menos sin mención | `sin_info` (como NOTA-017) |
| Otro estudio | Terminó antes del 16-06-2026 | `no_cumple` |
| Otro estudio | Terminó después o sigue activo | `cumple` |
| Otro estudio | Fecha parcial que cruza el 16-06-2026 | `sin_info` |
| Otro estudio | Invitado, pero no ingresó | `no_cumple` |
| Otro estudio | Sin mención | `sin_info` |
| Otro estudio | «Estudio» en otro sentido | No cuenta |

**Convenciones de EST-02**, fijadas el 19-12-2026, antes de escribir sus notas. Siguen las mismas ideas: ante la duda, `sin_info`.

| Criterio | Situación | Etiqueta |
|---|---|---|
| Edad | Solo año de nacimiento; 50 años exactos | Como en EST-01 |
| Diagnóstico | Fecha parcial que cruza el 16-06-2026 | `sin_info` |
| Diagnóstico | «De larga data», sin fecha, o solo falla renal aguda | `sin_info` |
| VFG | Varios valores con fecha | El más reciente |
| VFG | Varios sin fecha y con distinto estado | `sin_info` |
| VFG | Solo creatinina | `sin_info`; no se calcula la VFG |
| VFG | 30 o 59 exactos | `cumple` |
| VFG | ERC etapa 3, 3a o 3b sin valor | `cumple` |
| VFG | ERC etapa 1, 2, 4 o 5 sin valor | `no_cumple` |
| Diálisis o trasplante | En diálisis o con trasplante renal | `cumple` |
| Diálisis o trasplante | La nota descarta ambos, o dice «sin terapia de reemplazo renal» | `no_cumple` |
| Diálisis o trasplante | Solo se conversa, evalúa o prepara (por ejemplo, una fístula), y la nota descarta ambos por ahora | `no_cumple` |
| Diálisis o trasplante | Descarta uno y no menciona el otro, o no menciona ninguno | `sin_info` |
| AINE | Uso habitual, diario o casi diario | `cumple` |
| AINE | Uso ocasional por unos días, o suspendido | `no_cumple` |
| AINE | Lista de medicamentos sin AINE | `no_cumple` |
| AINE | Sin lista ni mención | `sin_info` |
| Embarazo | Todas las situaciones | Como en EST-01 |
| Expectativa de vida | Enfermedad terminal, cuidados paliativos o pronóstico menor a 1 año, escrito por el médico | `cumple` |
| Expectativa de vida | La nota dice que no hay enfermedades que limiten la expectativa de vida, o da un pronóstico favorable | `no_cumple` |
| Expectativa de vida | Sin mención | `sin_info` |

## 7. Evaluación

| Conjunto | Notas | Uso |
|---|---|---|
| Oficial etiquetado | 30 | Cumplir CA1–CA7 y R8 |
| Oficial sin etiqueta | 30 | Citas, datos personales y largo del aviso |
| Ajuste | 12 | Mejorar reglas y elegir modelos |
| **Prueba EST-01** | **28** | **Evaluación principal** |
| Prueba EST-02 | 10 | Generalización |

**Sistemas:** S1 palabras clave (la regla simple de R8: términos del archivo y una negación delante, sin leer números ni fechas; en una exclusión numérica, ver el término solo dice que se midió y se da por no cumplida salvo un `equivalente` de `cumple`), S2 reglas, S3 asistente (reglas y modelo) y el modelo solo.

**Métricas, en orden:** candidatos perdidos (meta 0), «revisar» convertidos en candidato (meta 0), avisos equivocados, macro-F1 del resultado, revisiones evitables, macro-F1 por criterio, ECE del modelo, citas literales (100 %), evidencia correcta (la oración citada está dentro de la evidencia de referencia, que puede abarcar varias oraciones) y datos filtrados (0). No se usa exactitud porque responder siempre «no usa insulina» acierta 27 de 30. Los resultados se muestran como conteos. También se informan la curva de umbrales, los segundos por nota y el costo: para Jev, el costo por nota calculado con los tokens medidos; USD 0 con los modelos locales y con solo reglas.

**Experimentos**, con la hipótesis en un commit antes de ejecutar:

| Experimento | Pregunta |
|---|---|
| exp-01 Modelo de decisión | ¿Qué modelo se usa? (regla de la sección 5). Resultado: Jev; los modelos locales quedan como alternativas; MedGemma 2 4B se probó como otro enfoque y se descartó; Gemini Decision 2 es opcional |
| exp-02 Aporte del modelo | ¿S3 evita errores peligrosos de S2, y cuántas revisiones cuesta? En la prueba de EST-01 y EST-02. Resultado en EST-02: el asistente (Jev con umbral) 6/10, 0 perdidos y 1 «revisar» → candidato; no cumple la regla previa. Resultado en EST-01: sí vale la pena; mismos errores peligrosos que S2 (1), 3 revisiones evitables frente a 13 y 10 resultados correctos más. Post hoc: Jev con umbral y sin reglas da 24/28 sin candidatos perdidos, y pasa a ser el modo del asistente |
| exp-03 Del texto al archivo | ¿Qué campos falla el borrador automático, con los textos de EST-01 y EST-02? Resultado: el porcentaje de campos engaña (con el prompt v1, GPT-6 Luna acierta el 94 % y pierde 3 candidatos por un equivalente con verbo); la validación con los ejemplos del texto lo detecta. Con el prompt v2 (post hoc), 152/154 campos. El borrador se hace con GPT-6 Luna (OpenAI; solo recibe el texto de criterios) |

Cada corrida queda en `experimentos/<exp>/corridas/<nombre>/` con `config.json` (modelo, hash del estudio, umbrales, commit), `respuestas.jsonl`, `metricas.json` y `errores.csv`. Se guardan los fracasos, no se sobrescriben corridas y las métricas se recalculan sin volver a ejecutar el modelo.

## 8. Interfaces

Todo en Python con `uv`: scripts en `scripts/` para probar y un CLI con Typer para la entrega. Los comandos llaman al núcleo, `evaluar_nota(estudio, nota) -> Ficha`, y no contienen lógica. No hay API: el enunciado acepta un CLI («basta notebook, CLI o API»), y como el núcleo está separado, una API podría agregarse sin tocar la lógica.

Comandos que existen hoy:

```bash
uv run tamizaje estudio validar EST-01
uv run tamizaje estudio aprobar EST-01
uv run tamizaje procesar --estudio EST-01 --nota NOTA-003    # con Jev
uv run tamizaje procesar --estudio EST-01 --todas
uv run tamizaje evaluar --estudio EST-01 --conjunto oficial
uv run tamizaje registrar PAC-303 visto --estudio EST-01
uv run tamizaje experimento exp-01 --modelo glide-0.8b|d1-2b|medgemma2-4b|jev [--dispositivo cuda|cpu]
uv run pytest
```

También existen `estudio estructurar EST-XX` (borrador desde `estudios/EST-XX/criterios.md`), `procesar --notas <csv>` y `experimento exp-02 --estudio EST-02`; el README los describe. Lo que esta spec preveía como `evaluar --conjunto dificil --curva-umbrales` quedó en `experimento exp-02` y en `scripts/curva_umbral.py`.

`procesar` usa Jev (necesita `TYPESAFE_API_KEY` en `.env`); sin clave se niega, y una nota que Jev no responde queda en `notas_sin_evaluar_<ID>.csv`.

**Dependencias de los modelos.** Las del proyecto son livianas; los modelos se instalan al correr, con `--with`, para no engordar el entorno:

```bash
# GLiDE-0.8B
uv run --index https://download.pytorch.org/whl/cu128 --with "transformers==5.17.0" --with torch --with jinja2 --with pillow tamizaje experimento exp-01 --modelo glide-0.8b
# d1-2B: transformers==5.19.0 y además torchvision
uv run --index https://download.pytorch.org/whl/cu128 --with "transformers==5.19.0" --with torch --with torchvision --with jinja2 --with pillow tamizaje experimento exp-01 --modelo d1-2b
# Jev (nube); necesita TYPESAFE_API_KEY en .env
uv run tamizaje experimento exp-01 --modelo jev
```

MedGemma 2 4B se sirve con Ollama en el equipo (`http://127.0.0.1:11434`); no necesita dependencias de Python adicionales.
**Estructura:** `src/tamizaje/` (existen `modelos`, `estudio`, `datos`, `enmascarar`, `oraciones`, `lector_reglas`, `lector_decision`, `modelo_local`, `modelo_nube`, `palabras_clave`, `fusion`, `nucleo`, `aviso`, `evaluar`, `experimentos`, `experimento02`, `experimento03`, `estructurar` y `cli`), `estudios/<ID>/` (texto y archivo de cada estudio), `notas/` (notas a evaluar), `estudios_ficticios/` y `datos_dificiles/` (notas etiquetadas de los experimentos), `experimentos/`, `resultados/`, `scripts/`, `tests/` y `README.md`. `03_estudios_clinicos/` no se modifica.

**Dependencias** (con `uv add`; nunca `pip`). Hoy el `pyproject.toml` declara `detars-pii` (el modelo de nombres), `pydantic`, `pyyaml` y `typer`, más `pytest` en desarrollo. La API de Jev se llama por HTTP, sin SDK. La clave de Typesafe la crea el autor y queda en `.env`. Los modelos de decisión se instalan con `--with`, como se muestra arriba. El borrador usa la API de OpenAI por HTTP (`OPENAI_API_KEY` en `.env`) o MedGemma 2 en Ollama.

## 9. Fases

| Fase | Contenido | Lista cuando | Estado (19-12) |
|---|---|---|---|
| 0 | Identidad de git del proyecto, repositorio | Primer commit sin datos del autor | ✅ Lista. Falta crear el repositorio en GitHub, cuando el autor lo pida |
| 1 | Esquema y `EST-01.yaml` a mano, regex de datos personales, reglas por clase, S1, resultado, aviso, registro, CLI y README inicial | CA1–CA6 con `--solo-reglas` y 210/210 etiquetas | ✅ Lista. Los nombres se ocultan con una heurística hasta la fase 3 |
| 2 | Notas de ajuste; notas de prueba en sesión aparte; revisión del autor | Conjuntos completos | ✅ Lista. Revisión de las notas de prueba hecha por 4 revisores independientes, a pedido del autor |
| 3 | Enmascarador de nombres | Cero nombres filtrados | ✅ Lista. DeTars-PII: 0 nombres filtrados y 0 caracteres de más en 72 notas ([resultado](../experimentos/enmascarador/resultado.md)) |
| 4 | Modelos de decisión (exp-01): Jev, modelos locales y MedGemma 2 como otro enfoque | Un modelo cumple la regla, o solo reglas | ✅ Lista. **Jev elegido** porque funciona mejor (10/12 frente a 5/12 de GLiDE en ajuste) e integrado en `tamizaje procesar`, con respaldo a solo reglas ([resultado](../experimentos/exp-01/resultado.md)). GLiDE-0.8B y d1-2B quedan como alternativas locales. MedGemma 2 se descartó: toma lo no mencionado como «no» y saca casos de revisión |
| 5 | Congelar, exp-02, errores y README | CA7 | ✅ Lista. Prueba ciega, una corrida (commit `5f8296f`): S3 acierta 23/28 resultados y 190/196 criterios, frente a 13/28 de S2 y 12/28 de S1. Pierde un candidato (PRU-02, igual que S2): una regla firme toma la insulina de la esposa ([resultado](../experimentos/exp-02/resultado.md)). Después, el asistente pasa a decidir con Jev sin reglas: 30/30, 10/12 y 24/28 con 0 candidatos perdidos (la prueba ya es post hoc) |
| 6 | EST-02 y borrador desde el texto (exp-03) | Tablas de EST-02 | ✅ Lista. EST-02: corrida única congelada en `c965c4b`; el asistente acierta 6/10 (S2 3/10), 0 candidatos perdidos y 1 «revisar» → candidato, así que no cumple la regla previa ([resultado](../experimentos/exp-02/resultado-EST-02.md)). Post hoc, con lecturas indecidibles a revisión y las aclaraciones de AINE y embarazo en el archivo: 8/10 y 0 errores peligrosos; con las aclaraciones leídas enteras, 9/10 (EST-01 sin cambios). exp-03: MedGemma 2 y GPT-6 Luna; con el prompt v2 (post hoc), Luna acierta 152/154 campos y 25/30 notas oficiales sin revisar, sin perder candidatos ([resultado](../experimentos/exp-03/resultado.md)) |

## 10. Criterios de aceptación

Verificado el 19-12-2026. Las pruebas automáticas están en `tests/`. Con `TAMIZAJE_CON_JEV=1` se corren con el modelo.

- [x] **CA1:** ningún candidato oficial queda como `no_candidato`.
- [x] **CA2:** todas las citas aparecen literalmente en su nota enmascarada; si no traen marcas, también en la original.
- [x] **CA3:** ningún dato personal de las 10 notas aparece en la salida; se prueba también con RUT propios.
- [x] **CA4:** NOTA-025 da `hba1c = sin_info` y `revisar`.
- [x] **CA5:** NOTA-028 da `insulina = cumple`, con cita, y `no_candidato`.
- [x] **CA6:** avisos de 60 palabras o menos, solo con el código del paciente.
- [x] **CA7:** el README muestra S1, S2 y S3 y 3 errores explicados, tomados de la prueba.
- [x] CA1–CA6 pasan con el modelo y con solo reglas (S2). Con Jev pasan las 8 pruebas de aceptación, incluidas las 210 etiquetas.
- [x] El código no nombra criterios de EST-01; con su archivo, las reglas aciertan las 210 etiquetas. Si una no se logra sin código específico, se informa como límite.
- [x] `EST-01.yaml` pasa la validación, y el motor rechaza archivos en borrador, con pendientes o modificados.
- [x] Cada ficha muestra origen y probabilidad por criterio, CIE-10, sexo y tipo de identificador con su valor N°231, y el hash del estudio.
- [x] Los códigos N°231 se leen de las listas oficiales; un código desconocido se informa y los de sexo 3, 93 y 99 dejan en `sin_info` los criterios que dependen del sexo.
- [x] Notas de prueba revisadas antes de ejecutar. Por decisión del autor (18-12), las revisaron 4 revisores independientes en vez del autor. Las de EST-02 las revisó una sesión aparte.
- [x] Los tres experimentos tienen hipótesis previa, corridas guardadas, tabla y errores; el README los resume con el análisis de errores por criterio y la curva de umbrales.
- [x] EST-02 evaluado sin cambios de código después de ver sus notas.
- [x] ~~Con `--solo-reglas` el asistente funciona sin internet y sin GPU~~ (se verificó el 19-12 y se quitó el 21-12 por decisión del autor: sin Jev no se evalúa). El README informa costo y segundos por nota de Jev (unos USD 0,00022 y 1,2 s).
- [x] A Jev (y a cualquier servicio externo) solo llega texto enmascarado: la última barrera revisa cada solicitud.

## 11. Límites y trabajo futuro

- Las notas propias son inventadas: muestran fallas ante dificultades conocidas, no el rendimiento en un hospital. EST-02 muestra que el motor corre con otro estudio y dónde falla, no cuánto acierta en cualquiera.
- La decisión final no es del asistente: solo ve lo escrito y puede equivocarse con confianza.
- **Dependencia de un servicio externo y pagado:** el modelo de decisión es Jev, en la nube. Hay un costo por nota (muy bajo), y sin conexión o clave el asistente no evalúa. La alternativa sin costo es GLiDE-0.8B local, con peor resultado (5 de 12 en ajuste).
- **Cifras de ajuste infladas:** las correcciones de prompt y fusión se hallaron mirando las 12 notas de ajuste. La medición honesta es la de las 28 notas de prueba (exp-02).
- **BERT propio:** un modelo afinado con pares de pregunta y oración, más liviano y capaz de correr en CPU, cuando haya notas variadas con etiquetas revisadas por personas.
- **Experimentación continua** tipo *autoresearch*, cuando haya cientos de notas etiquetadas: con las actuales no se distingue una mejora del azar.
