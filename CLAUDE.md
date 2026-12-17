# CLAUDE.md: desafío de talento UC CHRISTUS, problema 3

## Contexto del proyecto

Este repositorio es la entrega para el **desafío técnico de Talento UC CHRISTUS** (https://talento.ucchristus.ai/), un proceso de selección para 4 cargos de un equipo nuevo de desarrollo de software con IA. Ese equipo construirá una plataforma que ayuda a los equipos de salud a acompañar a cada paciente durante su tratamiento, para que nadie se pierda un control.

El desafío ofrecía 6 problemas y se elige uno solo, sin poder cambiarlo. Aquí se resuelve el **problema 3, de IA y datos**: un asistente que lee una nota clínica, la compara con los criterios del estudio ficticio EST-01 y avisa al médico si la persona podría ser candidata, con la evidencia textual de cada criterio.

| Etapa | Fecha | Qué pasa |
|---|---|---|
| **Desafío técnico** (etapa actual) | 16 al 22 de diciembre de 2026 | 7 días para entregar; el sitio estima de 4 a 6 horas de trabajo |
| Revisión de entregas | 23 al 30 de diciembre | El equipo técnico revisa sin ver el nombre ni el CV |
| Aviso a finalistas | 31 de diciembre | Invitan a cerca de 20 personas |
| Build Day | 8 de enero de 2027, Santiago | Trabajo presencial en equipos de 4, con los mismos datos ficticios, y defensa ante un jurado técnico |

- **Se permite usar IA.** La entrega pide explicar las decisiones técnicas, cómo se probó y qué se hizo con ayuda de IA.
- **Todos los datos son ficticios.** Nunca usar información real de pacientes.
- **La revisión es anónima.** No escribir en el repositorio nombres, correos, empleadores ni clientes del autor.
- **La solución se defiende en persona.** El autor debe poder explicar cada decisión, así que se prefiere lo simple y explicable.

## Indicaciones de trabajo

- **Prioridad:** primero los criterios de aceptación (CA1 a CA7), después los «Suma si…».
- **Spec:** [docs/spec-asistente-estudios.md](docs/spec-asistente-estudios.md). Léela antes de programar.
- **Datos originales:** `03_estudios_clinicos/` (no modificar).
- **Experimentos:** cada corrida se guarda en su carpeta dentro de `experimentos/`, con la hipótesis escrita antes de ejecutar. También se guardan los fracasos.
- **Python con `uv`**, documentos en Markdown y español neutro.
- **Scripts y CLI, sin notebooks:** las pruebas exploratorias van como scripts en `scripts/`; la entrega se usa con el comando `tamizaje` (Typer). Todo con `uv`: `uv add`, `uv sync` y `uv run`, nunca `pip`.

## Trampas de los datos

- En las exclusiones, `cumple` significa que **la exclusión se da** (`insulina = cumple` quiere decir que usa insulina). En textos para personas, dilo con palabras claras.
- Existe un cuarto valor, `no_aplica`, solo para embarazo: hombres o más de 50 años. A los 50 exactos sí aplica.
- La fecha de referencia es el **16-12-2026**, no la fecha de hoy.
- `LEEME.txt` menciona RUT en las notas, pero no hay ninguno. Hay que ocultarlos igual. Los inventados tienen dígito verificador inválido: no valides ese dígito al detectarlos.
- Las 60 notas salen de una plantilla. Unas reglas con regex escritas después de verlas aciertan las 210 etiquetas, así que ese resultado no demuestra que el asistente entienda notas reales.

## El problema (enunciado)

> Texto del sitio, ordenado en Markdown sin cambiar el contenido.

### Estudios clínicos: aviso al médico de un posible candidato

Construir un asistente que lea la nota clínica de un paciente, la compare con los criterios de un estudio clínico y avise al médico tratante cuando la persona podría ser candidata, mostrando la evidencia exacta de cada criterio. La decisión siempre es de las personas.

En un centro ficticio, un estudio clínico necesita pacientes que cumplan una larga lista de criterios de inclusión y exclusión. Revisar notas clínicas una por una toma tiempo que el médico no tiene durante la consulta, y muchas personas que podrían participar no se identifican a tiempo. Además, las notas traen datos personales que no deben circular.

### Quién lo usa

- **Médico tratante:** recibe el aviso y decide si conversa con el paciente.
- **Equipo científico del estudio:** define los criterios y confirma la elegibilidad.
- **Responsable de privacidad:** exige que los datos personales no salgan de la nota.

### Historias de usuario

1. Como médico, quiero recibir un aviso breve cuando uno de mis pacientes podría calificar para el estudio, con la evidencia de la nota que lo respalda.
2. Como médico, quiero ver para cada criterio si se cumple, no se cumple o no hay información, con la frase exacta de la nota.
3. Como equipo científico, quiero saber qué criterios no se pudieron verificar para pedir el dato que falta.
4. Como responsable de privacidad, quiero que nada de lo que se muestre o se envíe a un servicio externo contenga datos personales.
5. Como equipo científico, quiero medir con números cuánto acierta el asistente antes de usarlo.

### Reglas de negocio

| # | Regla |
|---|---|
| R1 | El estudio ficticio EST-01 (no es un protocolo real) busca personas con diabetes tipo 2. Inclusión: edad de 40 a 75 años; diagnóstico hace 1 año o más; HbA1c entre 7,5 % y 10 %. Exclusión: embarazo; insuficiencia renal grave; uso de insulina; participación en otro estudio en los últimos 6 meses. |
| R2 | Para cada criterio, el asistente responde «cumple», «no cumple» o «sin información», y cita la frase textual de la nota que lo respalda. |
| R3 | Toda cita debe aparecer literalmente en la nota. Una cita inventada o alterada es un error grave. |
| R4 | Resultado por paciente: «posible candidato» si cumple todas las inclusiones y ninguna exclusión; «no candidato» si incumple alguna inclusión o cumple alguna exclusión; «revisar» si falta información para decidir. |
| R5 | Ante la duda se prefiere «revisar». Un candidato etiquetado nunca puede quedar como «no candidato». |
| R6 | Los datos personales de las notas (nombres, teléfonos, correos y RUT inventados) se ocultan antes de procesarlas y no pueden aparecer en la salida ni en lo que se envíe a un modelo externo. |
| R7 | El aviso al médico tiene como máximo 60 palabras, usa solo el código del paciente (PAC-###) y dice qué criterios se cumplen y cuáles faltan. No contacta al paciente. Se registra si el médico lo vio, aceptó evaluar o descartó. |
| R8 | Mides tu asistente contra las 30 notas etiquetadas con una métrica que justifiques y lo comparas con una regla simple de palabras clave. Si usas un servicio pagado, informas el costo por nota; se acepta un modelo local o simulado. |

### Criterios de aceptación

| # | Dado / cuando / entonces |
|---|---|
| CA1 | Dadas las 30 notas etiquetadas (10 candidatos, 14 no candidatos y 6 por revisar), cuando se ejecuta la evaluación, entonces ninguno de los 10 candidatos queda como «no candidato». |
| CA2 | Dadas todas las citas de la salida, cuando se comprueba cada una contra su nota, entonces todas aparecen literalmente en ella. |
| CA3 | Dadas las 10 notas con datos personales inventados, cuando se procesan, entonces ninguno de esos datos aparece en la salida ni en lo enviado a un modelo externo. |
| CA4 | Dada una nota sin el valor de HbA1c, cuando se evalúa, entonces ese criterio queda «sin información» y el paciente en «revisar». |
| CA5 | Dada una nota que menciona uso de insulina, cuando se evalúa, entonces la exclusión se marca como cumplida con la frase de la nota y el paciente queda como «no candidato». |
| CA6 | Dado un aviso generado, cuando se revisa, entonces tiene 60 palabras o menos y no contiene datos personales. |
| CA7 | Dada la evaluación final, entonces el README muestra la métrica del asistente, la de la regla simple y 3 errores explicados. |

### Archivos que recibes

| Archivo | Contenido |
|---|---|
| `criterios_EST-01.md` | Criterios de inclusión y exclusión del estudio ficticio, con ejemplos de cómo suelen escribirse en una nota. |
| `notas_clinicas.csv` | 60 notas clínicas ficticias en texto libre (80 a 200 palabras): nota_id, paciente_id, tipo de identificador, sexo biológico (código), medico_id, texto. Diez traen datos personales inventados. |
| `etiquetas.csv` | Para 30 notas: nota_id, resultado esperado (candidato, no_candidato, revisar) y el valor correcto de cada criterio. |
| `ejemplos_aceptacion.json` | Notas del paquete que sirven para los criterios de aceptación 4 y 5, y los demás criterios explicados. |
| `CODIGOS_N231.md` | Códigos de la Norma Técnica N°231 usados (tipo de identificador, sexo biológico) y copia de esas listas; indica el código CIE-10 de la diabetes tipo 2 (E11). |
| `LEEME.txt` | Aviso de datos 100 % ficticios. Los datos personales de las notas son inventados a propósito para probar su ocultamiento. |

### Qué entregas

- Código del asistente y de la evaluación (notebook o script reproducible).
- Tabla de resultados y ejemplos de errores.
- README con decisiones, resultados, límites, resguardos de privacidad y costo.

### Suma si…

- Codifica el diagnóstico con la CIE-10 (diabetes tipo 2: E11).
- Análisis de errores por criterio.
- Prueba con notas ambiguas, abreviadas o con negaciones («no usa insulina»).
- Funciona sin servicios pagados.

### Fuera de alcance

- Entrenar con datos reales de pacientes.
- Contactar al paciente.
- Interfaz elaborada (basta notebook, CLI o API).

### Pregunta para la defensa en el Build Day

Muestra una nota donde tu asistente se equivoca y explica por qué la decisión final no debe ser suya.
