# exp-02, parte EST-02: ¿el asistente sirve para otro estudio? Resultado

Una sola corrida, el 19-12-2026, con el sistema congelado en el commit `c965c4b`: [`corridas/EST-02-prueba-20261219-152755`](corridas/EST-02-prueba-20261219-152755). La hipótesis está en [hipotesis-EST-02.md](hipotesis-EST-02.md), commit `fa28826`, escrita antes de que existieran las notas. Las notas las escribió una sesión aparte que solo vio el texto de los criterios, y las revisó otra, también aparte (70/70 criterios coinciden, sin dudas). El autor aprobó el archivo del estudio antes de correr.

## Respuesta

**No cumple la regla fijada antes de correr.** El motor funciona con otro estudio sin cambiar el código:

- lee el archivo;
- aplica el criterio abierto;
- no pierde candidatos;
- cumple CA2, CA3 y CA6.

Pero falla dos de las tres condiciones:

- un «revisar» termina como «posible candidato» (E2P-10);
- acierta 6 de 10 resultados, y el mínimo era 7.

Los otros 3 errores de resultado van hacia «revisar», el lado seguro.

| Condición | Resultado |
|---|---|
| Sin errores peligrosos | ❌ 0 candidatos perdidos, pero 1 «revisar» → candidato |
| Al menos 7 de 10 resultados | ❌ 6 de 10 |
| Sin fallas de CA2, CA3 ni CA6 | ✅ |

## Tabla

| Métrica | Asistente | S1 palabras clave | S2 reglas | S3 fusión* | Modelo solo* |
|---|---|---|---|---|---|
| Candidatos perdidos | **0** | 3 | 0 | 0 | 0 |
| «Revisar» → candidato | **1** | 0 | 0 | 0 | 1 |
| Avisos equivocados | 1 | 2 | 2 | 1 | 1 |
| Revisiones evitables | 3 | 3 | 6 | 3 | 3 |
| Resultados correctos | **6/10** | 2/10 | 3/10 | 5/9 | 5/9 |
| Criterios correctos | **58/70** | 37/70 | 37/70 | 57/63 | 57/63 |
| Macro-F1 del resultado | 0,624 | 0,169 | 0,255 | 0,556 | 0,579 |

\* Sobre 9 notas: en E2P-07 el modelo no se consultó (ver error 3), así que S3 y el modelo solo no tienen respuesta.

- **Operación:** 1,45 s por nota en promedio y USD 0,00021 por nota. El máximo fue de 12 s, por los reintentos en E2P-07.
- **Calibración:** ECE del modelo solo de 0,027.
- **Citas:** 0 no literales. De las 47 citas de criterios acertados, 43 apuntan a la evidencia etiquetada.
- **Privacidad:** 19 datos personales en 3 notas; 0 fugas y 0 datos en la salida.

## Errores

### 1. E2P-10: un «revisar» sale como candidato (el error peligroso)

> «En junio de 2026 se le diagnostica enfermedad renal crónica…»

El criterio pide un diagnóstico del 16-06-2026 o antes. «Junio de 2026» puede ser antes o después de esa fecha, así que la convención dice `sin_info`.

- **El código lo leyó bien:** marcó «la fecha cruza el 16-06-2026».
- **El modelo lo pisó:** en el modo actual, si el código no puede decidir un criterio numérico o de fecha, pregunta al modelo. Jev respondió «sí» con 0,88, sobre el umbral de 0,80, y el criterio quedó `cumple`.
- **Qué falla:** es un error de diseño del motor, no de las notas. El código no distingue «no encontré el dato» de «encontré el dato y no alcanza para decidir». En el segundo caso, el modelo no debería poder resolver.

### 2. Listas de medicamentos sin AINE (E2P-03, E2P-04 y E2P-08)

La convención dice que una lista de medicamentos sin AINE cuenta como `no_cumple`. Jev respondió «sin dato» o «no» bajo el umbral (0,53 en E2P-03), y las tres notas fueron a «revisar».

- **Qué falta:** el archivo del estudio no le dice al modelo que la lista cuenta. En EST-01 pasa algo parecido con la insulina, pero la frase «No usa insulina» suele estar escrita.
- **Por qué no se corrigió:** la convención estaba en la spec, pero no llegó a las `aclaraciones` del YAML. Corregirlo cambiaría el archivo aprobado.
- **Efecto:** el error es seguro, porque esas notas van a revisión. E2P-03 y E2P-04 son candidatos: el médico recibe igual un aviso, pero como «requiere revisión» y no como «posible candidato».

### 3. E2P-07: el enmascarador tomó «AINE» por un nombre

DeTars-PII marcó «AINE» como nombre de persona. La última barrera revisa que ningún dato detectado en la nota salga en la solicitud. Como el propio criterio del estudio dice «AINE», bloqueó el envío y la nota se evaluó con solo reglas.

- **Resultado igual correcto:** las reglas encontraron el naproxeno diario y la nota salió `no_candidato`.
- **Por qué importa:** es una falla segura, pero muestra que un término del estudio puede chocar con el enmascarador. Con otra nota, eso deja al asistente sin modelo.

### Otros errores de criterio, sin efecto en el resultado o hacia «revisar»

- **E2P-06, VFG:** hay tres valores con fecha y el más reciente, 63, deja la VFG fuera del rango. El código vio varios valores y preguntó a Jev, que respondió «no» con 0,63, bajo el umbral. La nota fue a «revisar» en vez de «no candidato».
- **E2P-05, embarazo:** la edad viene escrita como «63a», que el código no lee (es un límite conocido de EST-01). Sin edad, no se sabe si el embarazo aplica. El resultado no cambia, porque el trasplante ya descarta.
- **E2P-04, expectativa de vida:** dice «pronóstico favorable». Jev respondió «no» con 0,77, bajo el umbral de 0,80.

## Predicciones

| Predicción | Resultado |
|---|---|
| Asistente sin candidatos perdidos ni «revisar» → candidato | Perdidos 0 ✅; «revisar» → candidato 1 ❌ |
| Asistente con 7 a 9 resultados correctos | ❌ 6 |
| Asistente con 60 a 67 criterios correctos | ❌ 58 |
| Asistente con 0 a 2 revisiones evitables | ❌ 3 |
| S1 con 1 o más candidatos perdidos y 2 a 5 resultados correctos | ✅ 3 perdidos y 2 correctos |
| S2 sin candidatos | ✅ 0 avisos de candidato; 3 resultados correctos |
| Fallas del asistente en la expectativa de vida y el AINE ocasional | En parte: el AINE falló por las listas, no por el uso ocasional; la expectativa de vida, una vez (0,77). No se previó la fecha parcial |
| Menos de 2 s y unos USD 0,0002 por nota; ECE menor que 0,05 | ✅ 1,45 s, USD 0,00021 y 0,027 |

## Qué se aprende

- **El motor sí es genérico.** Un estudio nuevo, con un criterio abierto y la VFG con el papel opuesto, corrió sin tocar el código. Y supera con amplitud a las reglas, con 6/10 frente a 3/10.
- **El error peligroso viene del diseño, no de EST-02.** Una fecha parcial que cruza el límite también puede aparecer en EST-01. La corrección de fondo es que una lectura «indecidible» del código no la pueda resolver el modelo. Se deja como trabajo siguiente; todo lo que se mida después sobre estas notas sería post hoc.
- **Las convenciones tienen que llegar al archivo.** Lo que el equipo científico decide al etiquetar (que una lista sin AINE cuenta como no) debe estar en las `aclaraciones`, porque es lo único que el modelo lee.
