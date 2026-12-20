# exp-03 con GPT-6.2 Sol: hipótesis

Escrita el 20-12-2026, antes de correr. El autor pidió probar si pasar de Luna a Sol mejora el borrador del archivo del estudio.

## Qué se compara

- **Modelo:** `gpt-6.2-sol`, el Sol más reciente al que da acceso la clave. Los otros disponibles son `gpt-6-sol` y `gpt-6.1-sol`. Según los agregadores de precios, cuesta USD 2 por millón de tokens de entrada y USD 10 por millón de salida, frente a USD 0,10 y 0,50 de Luna: unas 20 veces más.
- **Todo lo demás igual a Luna v2:** prompt v2, Structured Outputs estricto, `reasoning_effort: "none"`, temperatura 0, mismos textos de EST-01 y EST-02, misma comparación con los archivos escritos a mano y la misma evaluación con reglas de las 30 notas oficiales, usando el borrador sin revisar.
- **Referencia:** Luna v2, corrida `openai_gpt-6-luna-v2-20261219-154053`: 152/154 campos, 25/30 notas oficiales y 0 candidatos perdidos.
- **Variación:** el 20-12, dos borradores de EST-01 con Luna y el mismo prompt dejaron pendientes distintos, aun con temperatura 0. Por eso se corre **Sol dos veces y Luna una vez más**, para ver si una diferencia entre modelos es mayor que la de un mismo modelo entre corridas.

**Sesgo a favor de Luna:** el prompt v2 se escribió mirando los errores de Luna con el v1. Si Sol empata, eso no prueba que sean iguales con un prompt neutral.

## Predicciones

- **Calidad:** Sol iguala o supera a Luna en campos (152/154 o más) y en las 30 notas oficiales (25/30 o más), sin candidatos perdidos.
- **Dónde gana:** los residuos de Luna son términos que el texto no trae, como «estudio» sin «clínico». Sol tampoco los inventa, porque el prompt pide no agregar palabras que no estén en el texto: la mejora, si la hay, es pequeña.
- **Costo:** menos de USD 0,02 por borrador. No importa, porque se genera una vez por estudio.

## Regla de decisión, fijada antes

Sol pasa a ser el modelo por defecto de `estudio estructurar` solo si se cumplen las tres condiciones en sus dos corridas:

1. 0 candidatos perdidos.
2. Más notas oficiales correctas que Luna en sus dos corridas, la de referencia y la nueva.
3. No más pendientes que Luna.

Si no, se mantiene Luna, que es 20 veces más barata. En cualquier caso, el borrador lo revisa y aprueba una persona.

## Agregado antes de correr (20-12-2026)

La primera llamada a `gpt-6.2-sol` falló con un error 400: no acepta `reasoning_effort: "none"`, solo `low` o más, ni temperatura 0. `gpt-6.1-sol` tampoco. `gpt-6-sol` sí acepta las mismas condiciones que Luna. Por eso se corren dos comparaciones, sin cambiar las predicciones ni la regla:

- **`gpt-6-sol`, en igualdad de condiciones:** sin razonamiento y con temperatura 0, dos corridas. Mide solo el cambio de Luna a Sol.
- **`gpt-6.2-sol`, con `reasoning_effort: "low"`:** el mínimo que acepta, con la temperatura por defecto, dos corridas. Mide Sol más reciente con algo de razonamiento. Si gana, no se sabe si fue el modelo o el razonamiento.

En las corridas que fallaron no llegó a generarse ningún borrador, así que sus carpetas vacías se borraron.
