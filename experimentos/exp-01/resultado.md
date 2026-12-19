# exp-01: resultado (18-12-2026)

La hipótesis previa y los dos cambios al motor, con su motivo, están en [hipotesis.md](hipotesis.md). Las corridas están en `corridas/`, incluidas las que tenían errores. Equipo: GPU RTX 4060 Laptop de 8 GB, bf16.

## Corridas válidas (después de los dos cambios)

| | d1-2B | GLiDE-0.8B |
|---|---|---|
| Segundos por nota (media / máximo) | 2,59 / 7,84 | 2,18 / 5,97 |
| CA1–CA6 | ✅ | ✅ |
| Candidatos perdidos en ajuste (S3) | 0 | 0 |
| Criterios de ajuste: S2 → S3 | 65 → 74 de 84 | 65 → 75 de 84 |
| Modelo solo, acierto en criterios de ajuste | **85,7 %** | **83,3 %** |
| ECE del modelo solo | 0,086 | 0,050 |
| ¿Cumple la regla? | ✅ | ✅ |

**Elegido: GLiDE-0.8B.** Los dos cumplen la regla. La hipótesis decía «el primero del orden», pero el autor cambió el criterio después de esta corrida: el orden de la lista se armó por intuición, no por evidencia. El nuevo criterio es elegir **el más liviano entre los que cumplen**. Con 12 notas de ajuste, las diferencias de acierto entre los dos están dentro del azar. El peso, en cambio, decide dónde puede correr el asistente: GLiDE pesa 1,5 GB y d1-2B 3,9 GB. GLiDE además tiene mejor calibración (ECE 0,050 frente a 0,086). Jev-Style 2B y Laya no se prueban. Jev-Style 0.8B pesa lo mismo que GLiDE, pero su puntaje en el Decision Index es mucho menor.

## Lo que muestra

- **El modelo suma en los criterios, no todavía en el resultado.** S3 corrige 9 o 10 criterios de ajuste que las reglas dejaban en `sin_info`, como «DM2», «TFG» y «Lantus». Pero el resultado por nota casi no cambia: S2 y S3 aciertan 2 de 12. Cada nota de ajuste tiene más de un criterio difícil, y basta uno sin confirmar para que la nota quede en revisión.
- **Seguridad:** ningún candidato perdido con S3, en las notas oficiales ni en las de ajuste. El modelo solo, sin reglas ni umbral, sí pierde candidatos: 2 con d1-2B y 1 con GLiDE. Eso respalda usarlo junto con las reglas y no en su lugar.
- **Predicciones de la hipótesis:**
  - Se cumplieron: velocidad, CA1–CA6, 0 candidatos perdidos, acierto del modelo solo entre 75 % y 85 % y ECE bajo 0,10.
  - No se cumplió: «S3 acierta al menos 7 de 12 resultados». Acertó 2.
- **Límite de diseño:** en criterios numéricos, si la oración elegida no trae el término, el código no lee el valor. Pasa en AJU-05, con «Actual 8,9 %» en una oración aparte de «HbA1c».

## Pendiente

- Fila de comparación con Jev.
- Usar d1-2B en `tamizaje procesar`. Hoy el comando sigue con el respaldo de solo reglas.
