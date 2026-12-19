# exp-03 con GPT-6 Luna: hipótesis

Agregado el 19-12-2026, después de ver el resultado de MedGemma ([resultado.md](resultado.md)) y antes de correr con GPT-6 Luna. Lo pidió el autor: probar un modelo generativo externo más capaz. La hipótesis original ([hipotesis.md](hipotesis.md)) no se modifica.

## Diseño

- **Modelo:** GPT-6 Luna de OpenAI (`gpt-6-luna`), el Luna más reciente de la [documentación de OpenAI](https://developers.openai.com/api/docs/models/gpt-6-luna) (no existe un «GPT-6.1 Luna»). Cuesta USD 0,10 por millón de tokens de entrada y USD 0,50 de salida.
- **Llamada:** Chat Completions con Structured Outputs estricto, sin razonamiento (`reasoning_effort: none`) y con temperatura 0, para compararlo con MedGemma en igualdad de condiciones.
- **Prompt y comparación:** el mismo prompt, el mismo ejemplo inventado y el mismo esquema que con MedGemma. El modo estricto exige marcar todos los campos como requeridos; los opcionales ya admitían null, así que el significado no cambia. La comparación con los archivos a mano y la evaluación de las 30 notas oficiales son las mismas.
- **Privacidad:** a OpenAI solo se envía el texto de criterios. No trae datos de pacientes.
- **Una corrida.** El prompt no se ajusta después de verla.

## Predicciones

- **Campos:** acierta entre el 95 % y el 100 % de los 77 campos de cada estudio. Eso es igual o mejor que MedGemma, que logró 94,8 % y 92,2 %.
- **Errores de MedGemma:**
  - **Expectativa de vida:** sale `abierto`.
  - **«En los últimos 6 meses»:** queda como ventana y no como antigüedad.
- **Edad:** el error de MedGemma, que buscó «Edad» en vez de «años», puede repetirse. El ejemplo del prompt no trae un criterio de edad, así que no es seguro que lo corrija.
- **Efecto en pacientes:** con el borrador de EST-01 sin revisar, S2 acierta al menos 25 de las 30 notas oficiales.
- **Costo:** menos de USD 0,01 por estudio.
