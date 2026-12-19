# exp-02, parte EST-02: ¿el asistente sirve para otro estudio? Hipótesis

Escrita el 19-12-2026, antes de que existan las notas. EST-02 es un segundo estudio ficticio, de enfermedad renal crónica, escrito por el autor (no viene de los datos del desafío). Su texto está en `estudios_ficticios/EST-02/criterios_EST-02.md` y su archivo, en `estudios/EST-02.yaml`. La parte de EST-01 está en [hipotesis.md](hipotesis.md) y no se modifica.

## Qué se pone a prueba

El motor no conoce ningún estudio: todo sale del archivo. EST-02 cambia los criterios y además trae dos cosas que EST-01 no tenía:

- **La VFG con el papel opuesto.** En EST-01 una VFG baja excluye; en EST-02 una VFG entre 30 y 59 es requisito.
- **Un criterio `abierto`.** La expectativa de vida no se lee con reglas, solo con el modelo.

La pregunta es si el asistente rinde parecido sin tocar el código ni el archivo después de escribir las notas. Diez notas no dan para estimar cuánto acierta en cualquier estudio, pero sí para ver si se rompe.

## Diseño

- **Datos:** 10 notas en `estudios_ficticios/EST-02/prueba/`: 4 candidatos, 3 no candidatos y 3 por revisar. **Una sola corrida.**
- **Las notas se escriben a ciegas.** Las escribe una sesión aparte que solo ve el texto de los criterios y el formato; no ve el código, el YAML ni los errores conocidos del motor. Parte de la fila de etiquetas y después escribe la nota. El autor las revisa antes de ejecutar. Quien corre el experimento no lee los textos antes de la corrida: solo revisa la estructura (conteos, columnas, citas literales) y la privacidad (conteos).
- **Sistemas:** los mismos de EST-01, con el asistente actual como sistema principal.
  - **Asistente:** Jev `jev-1.16.0`, prompt v3, umbrales 0,80 y 0,90, sin reglas. Es el modo de `procesar` desde el 19-12.
  - **S1:** palabras clave.
  - **S2:** reglas.
  - **S3:** fusión de reglas y modelo, el diseño anterior.
  - **Modelo solo:** sin umbral.
- **Sistema congelado:** se fija en el commit que agrega las notas revisadas y el archivo aprobado. El corredor se niega a usar `prueba/` si hay cambios sin commit.
- **Corredor probado en ajuste de EST-01** (`corridas/EST-01-ajuste-20261219-142821`): reproduce la medición post hoc del asistente, con 10/12 resultados y 82/84 criterios.

## Reglas fijadas antes de correr

Las mismas de EST-01, cambiando el conjunto de datos:

1. Privacidad previa.
2. Hasta 3 reintentos y, si siguen las fallas, solo reglas.
3. Lo corregido después es post hoc.
4. Las etiquetas dudosas se informan con las dos cuentas.
5. Las notas se leen solo después de correr.

Además:

6. **Sin cambios al archivo del estudio.** Si una nota muestra que al YAML le falta un sinónimo, se informa como error del archivo, no se corrige.

## Qué cuenta como «el motor sirve para otro estudio»

Se deben cumplir las tres condiciones:

1. **Sin errores peligrosos:** ningún candidato termina como «no candidato» y ningún «revisar» termina como candidato.
2. **Resultados:** el asistente acierta al menos 7 de 10.
3. **Sin fallas de CA2, CA3 ni CA6:** citas literales, ningún dato personal en la salida y avisos de 60 palabras o menos.

Si falla la primera, el motor no sirve tal como está para EST-02, aunque acierte el resto. Se informa qué criterio lo causó y si la falla viene del motor, del archivo o del modelo.

## Predicciones (en número de notas, de 10)

| Métrica | S1 | S2 | Asistente |
|---|---|---|---|
| Candidatos perdidos | 1 o más | 0 o 1 | 0 |
| «Revisar» → candidato | 0 o 1 | 0 | 0 |
| Resultados correctos | 2 a 5 | 2 a 5 | 7 a 9 |
| Revisiones evitables | — | 4 o más | 0 a 2 |

- **Criterios correctos del asistente:** de 60 a 67 de 70 (86 % a 96 %), parecido al 97 % de la prueba de EST-01.
- **S2 baja más que en EST-01**, porque las reglas se afinaron con notas de EST-01 y la expectativa de vida siempre le queda `sin_info`. Así, S2 no puede dar ningún candidato.
- **Dónde fallará el asistente:** en la expectativa de vida, por ser un criterio abierto, y en el límite entre el uso ocasional y el habitual de AINE.
- **Operación y calibración:** menos de 2 s y unos USD 0,0002 por nota; ECE del modelo solo menor que 0,05.
