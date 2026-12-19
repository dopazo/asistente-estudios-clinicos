# Notas difíciles de EST-01: formato

Notas clínicas ficticias, más difíciles que las oficiales, para medir el asistente con algo más que una plantilla. Todo es inventado: no hay pacientes, médicos ni teléfonos reales.

| Carpeta | Notas | Uso |
|---|---|---|
| `ajuste/` | 12 (AJU-01 a AJU-12) | Se miran al desarrollar: sirven para mejorar reglas y elegir el modelo |
| `prueba/` | 28 (PRU-01 a PRU-28) | **No se miran** hasta la evaluación final. Las escribe una sesión que no ve el código, y el autor las revisa antes de ejecutar |

## Archivos de cada carpeta

Todos en UTF-8, separados por coma, con comillas dobles cuando el texto lleva comas o saltos de línea.

**`notas.csv`**: mismas columnas que `03_estudios_clinicos/notas_clinicas.csv`.

```
nota_id,paciente_id,tipo_identificador,sexo_biologico_codigo,medico_id,texto
```

- `paciente_id`: PAC-5## en ajuste y PAC-6## en prueba. `medico_id`: MED-01 a MED-09.
- `tipo_identificador`: 7 (Número de Historia Clínica). `sexo_biologico_codigo`: 1 Hombre o 2 Mujer; en prueba, a lo más dos notas con 3, 93 o 99 (Norma Técnica N°231).
- `texto`: de 60 a 200 palabras, con la redacción variada de una nota real: abreviaturas, oraciones cortadas, listas, faltas menores de ortografía.

**`etiquetas.csv`**: mismas columnas que `03_estudios_clinicos/etiquetas.csv`, más la categoría.

```
nota_id,resultado,edad,diagnostico,hba1c,embarazo,renal,insulina,otro_estudio,categoria
```

- Valores por criterio: `cumple`, `no_cumple`, `sin_info` o `no_aplica` (este solo en embarazo). En las exclusiones, `cumple` significa que la exclusión se da.
- `resultado`: `candidato`, `no_candidato` o `revisar`, según R4: descarta si alguna inclusión es `no_cumple` o alguna exclusión es `cumple`; si no, `revisar` si falta alguna; si no, `candidato`.
- `categoria`: la dificultad principal, una de `abreviadas`, `negaciones`, `numeros_enganosos`, `fechas`, `otra_persona`, `dato_faltante` o `datos_personales`.

**`evidencia.csv`**: el texto que justifica cada criterio que no es `sin_info` ni `no_aplica`, copiado **literal** desde la nota. Suele ser una oración, pero puede abarcar varias si la evidencia está repartida, como en una nota real.

```
nota_id,criterio,cita
```

**`datos_personales.csv`**: cada dato personal escrito en la nota, literal.

```
nota_id,tipo,valor
```

- `tipo`: `nombre`, `telefono`, `correo` o `rut`. Teléfonos con el prefijo inventado +56 9 5550 ####, correos en `@correo-ficticio.cl` y RUT con dígito verificador inválido.

## Reglas para etiquetar

- Fecha de referencia: **16-12-2026**. Criterios: `03_estudios_clinicos/criterios_EST-01.md`.
- Convenciones: tabla «Convenciones de etiquetado» de `docs/spec-asistente-estudios.md` (sección 6). Ante la duda, `sin_info`; si los criterios no fijan un plazo, no se inventa uno.
- Primero se escribe la fila de `etiquetas.csv` con los valores verdaderos y después la nota que los produce.
