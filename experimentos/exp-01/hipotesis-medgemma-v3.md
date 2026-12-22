# MedGemma 2 4B con las preguntas v3 (hipótesis previa, 22-12-2026)

En la corrida del 18-12, MedGemma respondió «no» a datos que la nota no menciona (NOTA-015, NOTA-017 y NOTA-019). Esa corrida usó las preguntas v1, donde «sin dato» se describe solo como «La nota no lo dice o no permite decidirlo». Las v2 y v3 agregan «Si la nota no lo menciona, elige esta opción, aunque lo más probable sea que no», y solo se probaron con Jev y GLiDE. La comparación quedó incompleta: el error podía ser de las preguntas y no del modelo.

- **Qué cambia:** solo las preguntas, de v1 a v3. Mismo modelo, mismas 42 notas, temperatura 0, sin razonamiento y un token por respuesta.
- **Qué se mira:** el modelo solo, sin reglas. «Revisar» convertido en candidato (antes 3 en las notas del desafío y 3 en ajuste) y criterios correctos en ajuste (antes 78 de 84).
- **Predicción:** baja, pero no llega a 0. Con v1 respondía «no» con más de 0,999, y Jev elegía «sin dato» con 1,00 con esas mismas preguntas.
- **Cómo se lee:** si llega a 0, el problema era la pregunta y hay que decirlo. Si sigue, es una tendencia del modelo en esta configuración.
- **No cambia la elección de Jev por sí sola.** Las preguntas v3 se ajustaron mirando estas 12 notas con Jev, así que la comparación lo favorece.
