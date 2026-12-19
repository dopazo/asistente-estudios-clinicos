# exp-03: ¿qué campos falla el borrador automático? Hipótesis

Escrita el 19-12-2026, antes de correr con EST-01 y EST-02. El código se probó solo con un texto de criterios inventado (un estudio de asma) que no se guarda.

## Diseño

- **Modelo:** MedGemma 2 4B (`medgemma2:e4b`), servido por Ollama en el equipo, con temperatura 0 y salida JSON restringida por un esquema plano.
  - **Por qué este modelo:** ya está instalado, no envía nada afuera y no necesita una cuenta. El texto de criterios no trae datos de pacientes, así que un servicio externo también serviría; ese queda como trabajo futuro.
  - **Por qué no Jev:** Jev es un modelo de decisión, que solo elige entre opciones y no redacta.
- **Prompt:** describe cada campo e incluye un ejemplo inventado (IMC y warfarina) que no está en EST-01 ni en EST-02.
- **Entradas:** `03_estudios_clinicos/criterios_EST-01.md` y `estudios_ficticios/EST-02/criterios_EST-02.md`. **Una corrida por estudio.**
- **Referencia:** los archivos escritos a mano, `estudios/EST-01.yaml` y `estudios/EST-02.yaml`. El de EST-02 lo escribió la misma persona que el texto: es una referencia, no una verdad independiente.
- **Lo que llena el código, no el modelo:** id, fuente y su hash, fecha de referencia (se lee del texto con una expresión regular), umbrales, `estado: borrador` y `edad_segun`.

## Qué se compara

Los criterios se emparejan por `texto_original`; si no calza literal, por su orden en la lista.

- **Campos que deciden a quién se descarta.** Se comparan exacto, 11 por criterio:
  - `tipo` y `clase`;
  - `minimo`, `maximo`, `incluye_limites`, `unidad` y `numero_antes`;
  - `minimo_meses` y `ventana_meses`;
  - `lista_de_medicamentos`;
  - `aplica_si` (sexo y edad máxima).
- **Términos.** Se informa la cobertura: qué parte de los términos y sinónimos del archivo a mano aparece en el borrador. No se cuenta como falla, porque hay muchas listas válidas.
- **Validación.** Cuántos `pendientes` deja la validación. Por ejemplo, un `texto_original` que no es literal o un ejemplo que las reglas no reproducen.
- **Efecto en pacientes (solo EST-01).** S2 (solo reglas) sobre las 30 notas oficiales usando el borrador tal como salió, frente a 30/30 con el archivo a mano. Muestra qué pasaría si alguien aprobara el borrador sin revisarlo.

## Reglas fijadas antes de correr

1. El prompt y el esquema no se ajustan después de ver el borrador de EST-01 o EST-02. Si se ajustan, la corrida nueva es post hoc y se informan las dos.
2. Ningún borrador se aprueba en este experimento; quedan en `estudios/borradores/` y en la carpeta de la corrida.

## Predicciones

- **Estructura:** el borrador encuentra los 7 criterios de cada estudio, sin sobrantes, y la fecha de referencia sale bien.
- **Campos:** acierta entre el 80 % y el 95 % de los 77 campos de cada estudio.
- **Dónde fallará:**
  - **`aplica_si` del embarazo:** sexo y edad máxima, que vienen en una oración aparte del criterio.
  - **`incluye_limites` en «menor de 30»** (EST-01).
  - **La clase de la expectativa de vida** (EST-02): puede salir `presencia` en vez de `abierto`.
  - **`numero_antes` en la edad.**
- **Términos:** cobertura media entre 0,3 y 0,7. El archivo a mano trae sinónimos y equivalentes que el texto no menciona.
- **Pendientes:** al menos 1 por estudio, casi siempre por ejemplos que las reglas no reproducen.
- **Efecto en pacientes:** con el borrador sin revisar, S2 pierde al menos un resultado de los 30 oficiales. Es el motivo por el que el borrador lo aprueba una persona.
- **Tiempo:** menos de 2 minutos por estudio en este equipo.
