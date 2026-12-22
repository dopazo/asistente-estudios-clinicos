# exp-04: un ciclo más con Jev (hipótesis previa, 22-12-2026)

Quedan 7 notas con resultado equivocado de las 80 etiquetadas. Todas van a revisión sin necesitarlo. Al separar las causas, en solo tres la respuesta de Jev fue insuficiente:

| Causa | Notas | ¿Falla de Jev? |
|---|---|---|
| El código no lee la edad y borra la respuesta de Jev sobre embarazo, que era correcta (0,99 a 1,00) | PRU-11, PRU-12, PRU-22 | No |
| El enmascarador oculta «AINE», un término del estudio, y la nota no se envía | E2P-07 | No |
| La pregunta no le dice a Jev algo que el archivo del estudio sí sabe: qué significa una lista de medicamentos sin el fármaco, o «ERC etapa 4» | AJU-02, AJU-08 | En parte |
| Varias mediciones con fecha | E2P-06 | Sí |

## Cambios

Son generales y ninguno nombra un criterio de un estudio:

1. **Edad que el código no pudo leer:** si Jev responde sobre el criterio con probabilidad suficiente, vale su respuesta. Si responde «no», el resultado es el mismo aplique o no el criterio. Sin respuesta segura, sigue en «sin información».
2. **Un término escrito en el archivo aprobado del estudio no se oculta como nombre de persona.** Solo si coincide completo.
3. **Preguntas v4:** se agregan desde el archivo del estudio las expresiones equivalentes con su significado, y la convención de la lista de medicamentos.

## Predicciones

1. Los cambios 1 y 2 recuperan PRU-11, PRU-12, PRU-22 y E2P-07.
2. El cambio 3 recupera al menos una de AJU-02 y AJU-08.
3. E2P-06 sigue en revisión.
4. Ningún candidato descartado y ningún «revisar» convertido en candidato.

## Regla para adoptarlos

Se adopta cada cambio si no aparece ningún error peligroso en las 80 notas y ningún conjunto baja en aciertos (hoy 30/30, 10/12, 25/28 y 8/10). Si las preguntas v4 no cumplen, se mantienen las v3.

## Límite

Los cambios se diseñaron viendo estas notas. El resultado comprueba que los mecanismos funcionan, **no cuánto acertará con notas nuevas**. Para eso hacen falta notas escritas aparte, evaluadas una sola vez.
