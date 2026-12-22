# exp-04: un ciclo más con Jev. Resultado (22-12-2026)

La [hipótesis](hipotesis.md) y la regla para adoptar los cambios se escribieron antes de medir. Se mide con `scripts/ciclo_jev.py`; las cifras están en [metricas.json](metricas.json).

## Respuesta

**Se adoptan los tres cambios.** El asistente pasa de 73 a 78 aciertos en las 80 notas etiquetadas, sin descartar candidatos y sin avisar como candidato a alguien a quien le falta un dato.

| Notas | Antes | Cambios de código, preguntas v3 | Cambios de código y preguntas v4 (**adoptado**) |
|---|---|---|---|
| 30 del desafío | 30 | 30 | **30** |
| 12 para desarrollar | 10 | 10 | **12** |
| 28 para evaluar, EST-01 | 25 | 28 | **28** |
| 10 para evaluar, EST-02 | 8 | 9 | **8** |
| Candidatos descartados por error | 0 | 0 | **0** |
| Avisados como candidatos aunque faltaba un dato | 0 | 0 | **0** |

**Estas cifras no estiman el acierto con notas nuevas.** Los cambios se diseñaron viendo estas mismas notas. La referencia sigue siendo la primera vez que las vio: 23 de 28 y 6 de 10.

## Qué hizo cada cambio

- **Edad que el código no lee:** recupera PRU-11, PRU-12 y PRU-22. Jev ya había respondido bien.
- **Términos del estudio que no se ocultan:** E2P-07 ya se evalúa, y sale «no candidato», que es lo correcto.
- **Preguntas v4:** en AJU-02, la probabilidad de la respuesta correcta sube de 0,10 a 1,00 («ERC et. 4» equivale a VFG menor de 30). En AJU-08 sube de 0,43 a 1,00 (la insulina no está en la lista de medicamentos).
- **El costo de v4:** E2P-04 vuelve a revisión. Su respuesta correcta baja de 0,82 a 0,77 y queda bajo el mínimo de 0,80. Esa pregunta no cambió: es una variación al cambiar las otras preguntas de la misma solicitud, en un caso que ya estaba al borde.

Las preguntas v4 suman 2 notas y restan 1. Cumplen la regla fijada, que comparaba con las cifras de antes del ciclo (8 de 10 en EST-02), pero **la ganancia neta de una nota no se distingue del azar**. Lo más convincente son los dos saltos a 1,00, que ocurren justo donde la pregunta nueva agrega información.

## Predicciones

| Predicción | ¿Se cumplió? |
|---|---|
| Los cambios de código recuperan PRU-11, PRU-12, PRU-22 y E2P-07 | Sí |
| Las preguntas v4 recuperan al menos una de AJU-02 y AJU-08 | Sí, las dos |
| E2P-06 sigue en revisión | Sí |
| Ningún error peligroso | Sí |

No se predijo la pérdida de E2P-04.

## Qué queda

- **E2P-04:** «pronóstico favorable» como prueba de una expectativa de vida mayor a un año. Es una respuesta razonable con poca seguridad.
- **E2P-06:** tres VFG con fecha en dos oraciones. Jev reparte la probabilidad entre ambas.

Costo: 110 solicitudes, 635.080 tokens de entrada, USD 0,00024 por nota.
