# exp-03 con el prompt v2: hipótesis (post hoc)

Escrita el 19-12-2026, después de ver los borradores del prompt v1 con MedGemma y GPT-6 Luna, y antes de correr el v2. El autor pidió mejorar el prompt, porque los errores podían deberse a él.

**Es post hoc.** El prompt v2 se escribió conociendo los errores del v1 en EST-01 y EST-02, así que su resultado está inflado. No sirve como medida de cuánto acierta un prompt sobre un estudio nuevo.

## Qué cambia

El v2 agrega al prompt cómo usa el motor cada campo, sin nombrar ningún criterio de los dos estudios. La única excepción es la edad, que aparece en casi todo estudio.

- **Términos de un rango:** son la palabra pegada al número. Para la edad es «años», con `numero_antes`.
- **Equivalentes:** se buscan literales y sin mirar la negación. Por eso no deben llevar verbos como «usa X» o «está en X».
- **Campos por clase:** cada campo se llena solo en su clase. Una ventana de tiempo va en `ventana_meses`, no en `minimo_meses`.
- **Criterios abiertos:** es `abierto` todo lo que depende del juicio del médico, aunque nombre un plazo.
- **Aclaraciones y ejemplos:** van con las palabras del texto, sin inventar.

El esquema, el ejemplo inventado, la comparación y la llamada no cambian: sin razonamiento y con temperatura 0. Se corre con GPT-6 Luna y con MedGemma 2 4B, una vez cada uno.

## Predicciones

- **GPT-6 Luna:**
  - Ningún candidato perdido en las 30 notas oficiales.
  - Al menos 27 de 30 resultados correctos con el borrador sin revisar.
  - La expectativa de vida sale `abierto`.
- **MedGemma 2 4B:** mejora menos que Luna, porque un modelo pequeño sigue peor las instrucciones largas.
- **Pendientes:** los dos dejan menos pendientes que con el v1.
