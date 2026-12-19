# Enmascarador de nombres: resultado (18-12-2026)

Hipótesis previa en [hipotesis.md](hipotesis.md); corridas en `corridas/`; script en `scripts/comparar_enmascaradores.py`.
72 notas (60 oficiales y 12 de ajuste) con 12 nombres. CPU, sin GPU.

| Modelo | Nombres filtrados | Detecciones de más | Caracteres de más | s/nota | Carga (s) |
|---|---|---|---|---|---|
| **DeTars-PII** | **0** | **0** | **0** | 1,44 | 4,0 |
| GLiNER2-PII | 1 (NOTA-055) | 19 | 258 | 0,20 | 61,7 |
| BSC MEDDOCAN | 0 | 7 | 31 | 0,06 | 28,5 |

- **Elegido: DeTars-PII**, por la regla de la spec: cero nombres filtrados y, entre los que empatan, el que menos tapa de más.
- **GLiNER2-PII** dejó pasar «Antonia Núñez Núñez» y tapó «Paciente mujer», «Paciente masculino» y «madre».
- **BSC MEDDOCAN** no filtró nombres, pero tapó «madre», «hija» y un «:». Se confirma la hipótesis: tapar «madre» le quita al asistente justo el dato de que la insulina es de otra persona.
- La hipótesis de que ninguno tapa términos clínicos se cumplió.
- **Uso en el asistente:** DeTars-PII más la heurística de mayúsculas como segunda red (la unión tampoco tapa nada de más en las 72 notas). Si el modelo no carga, queda solo la heurística y se avisa.
- **Límite:** 12 nombres son pocos; cero filtraciones aquí no garantiza cero en notas reales. Las notas de prueba miden esto al final.
