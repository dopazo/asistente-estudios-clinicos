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

Los otros 3 errores de resultado (E2P-03, E2P-04 y E2P-06) van hacia «revisar», el lado seguro.

**Aviso de proceso:** antes de congelar, quien corre el experimento vio el resumen de dificultades por nota del subagente que las escribió (una línea por nota), no los textos. Entre ese momento y el congelamiento solo cambió el código de `estructurar` y del CLI, no el del asistente.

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

### 2. Dos candidatos van a «revisar» (E2P-03 y E2P-04)

Cada uno tiene más de un criterio bajo el umbral, así que ninguna corrección aislada los recupera.

- **E2P-03:** una lista de medicamentos sin AINE (Jev, «no» con 0,53) y una histerectomía para el embarazo. Jev eligió bien la oración, pero respondió «sin dato» con 0,68. El archivo trae «histerectomía» en `equivalentes.no_cumple`, pero en el modo actual decide el modelo y el equivalente solo llega como término de la pregunta.
- **E2P-04:** una lista sin AINE (Jev, «sin dato» con 0,80) y «pronóstico favorable» para la expectativa de vida (Jev, «no» con 0,77, bajo el umbral de 0,80).

En E2P-08 también falló el AINE, pero esa nota era «revisar» de todos modos.

**Listas de medicamentos sin AINE.** La convención dice que una lista sin AINE cuenta como `no_cumple`.

- **Qué falta:** el archivo del estudio no le dice al modelo que la lista cuenta. En EST-01 pasa algo parecido con la insulina, pero la frase «No usa insulina» suele estar escrita.
- **Por qué no se corrigió:** la convención estaba en la spec, pero no llegó a las `aclaraciones` del YAML. Corregirlo cambiaría el archivo aprobado.
- **Efecto:** el error es seguro, porque esas notas van a revisión. E2P-03 y E2P-04 son candidatos: el médico recibe igual un aviso, pero como «requiere revisión» y no como «posible candidato».

### 3. E2P-07: el enmascarador tomó «AINE» por un nombre

DeTars-PII marcó «AINE» como nombre de persona. La última barrera revisa que ningún dato detectado en la nota salga en la solicitud. Como el propio criterio del estudio dice «AINE», bloqueó el envío y la nota se evaluó con solo reglas.

- **Resultado igual correcto:** las reglas encontraron el naproxeno diario y la nota salió `no_candidato`.
- **Por qué importa:** es una falla segura, pero muestra que un término del estudio puede chocar con el enmascarador. Con otra nota, eso deja al asistente sin modelo.

### Otros errores de criterio, sin efecto en el resultado o hacia «revisar»

- **E2P-06, VFG:** hay tres valores con fecha y el más reciente, 63, deja la VFG fuera del rango. Jev eligió con 0,58 la oración de los valores antiguos (41 y 37) y respondió «no» con 0,63, bajo el umbral. La nota fue a «revisar» en vez de «no candidato».
- **E2P-05, embarazo:** la edad viene escrita como «63a», que el código no lee (es un límite conocido de EST-01). Sin edad, no se sabe si el embarazo aplica. El resultado no cambia, porque el trasplante ya descarta.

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

## Después de la corrida: lecturas indecidibles (post hoc)

El autor pidió corregir el error de diseño. Ahora, si el código lee el dato en la oración que eligió el modelo y la lectura es indecidible (una fecha parcial que cruza el límite), el criterio queda `sin_info` y el modelo no la resuelve. Vale para la antigüedad de un diagnóstico y para las ventanas de tiempo («en los últimos 6 meses»). Es un cambio del motor, no del archivo de EST-02.

Se midió con las respuestas de Jev ya guardadas, sin llamar de nuevo al modelo (`scripts/medir_con_respuestas_guardadas.py`):

| Conjunto | Antes | Después |
|---|---|---|
| EST-01 oficiales (30) | 30/30 | 30/30 |
| EST-01 ajuste (12) | 10/12 | 10/12 |
| EST-01 prueba (28) | 24/28 | 24/28 |
| EST-02 prueba (10) | 6/10, 1 «revisar» → candidato | **7/10, 0 «revisar» → candidato** |

Solo cambia E2P-10, que ahora va a «revisar». Con este cambio, EST-02 cumpliría las tres condiciones, pero **es post hoc**: la corrección se hizo después de ver la nota que falla, así que esto no reemplaza el resultado de la corrida única. Para medirlo sin sesgo harían falta notas nuevas.

## Después de la corrida: aclaraciones de AINE y embarazo (post hoc)

El autor agregó dos aclaraciones al archivo del estudio y lo aprobó de nuevo (commit `e315108`):

- **AINE:** una lista de medicamentos actuales sin AINE quiere decir que no los usa.
- **Embarazo:** una histerectomía o la menopausia descartan el embarazo.

Como el texto de las preguntas cambió, se volvió a consultar a Jev en las 10 notas, con el mismo corredor: [`corridas/EST-02-prueba-20261219-161124`](corridas/EST-02-prueba-20261219-161124). Incluye también la corrección de las lecturas indecidibles.

| Métrica | Corrida única | Indecidibles (guardadas) | + aclaraciones |
|---|---|---|---|
| Resultados correctos | 6/10 | 7/10 | **8/10** |
| Criterios correctos | 58/70 | 59/70 | **63/70** |
| Candidatos perdidos | 0 | 0 | 0 |
| «Revisar» → candidato | 1 | 0 | 0 |
| Revisiones evitables | 3 | 3 | 2 |

Con las aclaraciones, Jev responde «no» con 1,00 en el AINE de E2P-03, E2P-04 y E2P-08, y también en el embarazo de E2P-03, donde antes respondía «sin dato». E2P-03 pasa a ser «posible candidato».

Quedan tres errores, todos hacia «revisar» o sin efecto en el resultado:

- **E2P-04:** «pronóstico favorable», que Jev lee con 0,78, bajo el umbral de 0,80.
- **E2P-06:** la VFG, con varios valores en la nota.
- **E2P-07:** el enmascarador tapa «AINE». La nota se evaluó con reglas y el resultado salió correcto.

**Es post hoc.** Las aclaraciones se escribieron después de ver qué notas fallaban, así que el 8/10 no reemplaza al 6/10 de la corrida única. Lo que sí muestra es que las convenciones de etiquetado tienen que estar en el archivo, que es lo único que lee el modelo.

### Aclaraciones leídas enteras (post hoc)

Hasta `fa0b80a`, las aclaraciones del YAML eran listas en línea, y YAML las cortaba en cada coma: la pregunta llegaba a Jev con la frase partida y sin esas comas (por ejemplo, «…por ejemplo una enfermedad terminal o cuidados paliativos.» quedaba separada del resto). Se reescribieron como listas con comillas, el autor aprobó de nuevo los dos estudios y se volvió a consultar a Jev en las 80 notas etiquetadas ([`scripts/medir_aclaraciones.py`](../../scripts/medir_aclaraciones.py), [corrida](corridas/aclaraciones-20261219-200902)):

| Conjunto | Antes (respuestas guardadas) | Aclaraciones enteras |
|---|---|---|
| EST-01 oficial | 30/30, 210/210 criterios | 30/30, 210/210 |
| EST-01 ajuste | 10/12, 82/84 | 10/12, 82/84 |
| EST-01 prueba | 24/28, 191/196 | 24/28, 191/196 |
| EST-02 prueba | 8/10, 63/70 | **9/10, 64/70** |

En ningún conjunto hay candidatos perdidos ni «revisar» → candidato. Costo: USD 0,00023 por nota.

En EST-01 no cambia nada. En EST-02 cambia una nota, E2P-04: la expectativa de vida («pronóstico favorable») pasa de «no» con 0,78 a «no» con 0,82, sobre el umbral de 0,80, y la nota sale «posible candidato», como en la etiqueta. Es un cambio de 0,04 justo en el umbral, así que **no muestra que la frase entera sea mejor**: también podría ser variación del modelo. Lo que sí queda claro es que el arreglo no empeoró nada.

Quedan dos errores en EST-02, ninguno peligroso: E2P-06 (la VFG con varios valores, va a revisión) y E2P-07 (el enmascarador tapa «AINE» y la nota se evalúa con reglas; el resultado sale correcto).

## Qué se aprende

- **El motor sí es genérico.** Un estudio nuevo, con un criterio abierto y la VFG con el papel opuesto, corrió sin tocar el código. Y supera con amplitud a las reglas, con 6/10 frente a 3/10.
- **El error peligroso viene del diseño, no de EST-02.** Una fecha parcial que cruza el límite también puede aparecer en EST-01. Se corrigió después (sección anterior): una lectura indecidible del código ya no la resuelve el modelo.
- **Las convenciones tienen que llegar al archivo.** Lo que el equipo científico decide al etiquetar (que una lista sin AINE cuenta como no) debe estar en las `aclaraciones`, porque es lo único que el modelo lee. Agregarlas llevó el resultado a 8/10 (post hoc).
