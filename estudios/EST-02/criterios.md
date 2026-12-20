# Estudio ficticio EST-02 (no es un protocolo real)

Busca personas con enfermedad renal crónica moderada para evaluar un tratamiento de ejemplo. Lo escribió el autor de este repositorio para comprobar que el asistente sirve para un estudio distinto de EST-01; no viene de los datos originales del desafío.

## Criterios de inclusión (deben cumplirse los tres)
1. Edad de 45 a 80 años.
2. Enfermedad renal crónica diagnosticada hace 6 meses o más.
3. VFG entre 30 y 59 mL/min.

## Criterios de exclusión (no debe cumplirse ninguno)
1. Diálisis o trasplante renal.
2. Embarazo. Si la persona es hombre o tiene más de 50 años, este criterio no aplica.
3. Uso crónico de antiinflamatorios no esteroidales (AINE).
4. Expectativa de vida menor a 1 año.

## Cómo se decide
- posible candidato: cumple las tres inclusiones y ninguna exclusión.
- no candidato: incumple alguna inclusión o cumple alguna exclusión.
- revisar: falta información para decidir alguno de los criterios (y no hay otro motivo para descartar).
- Sin información no es lo mismo que no cumple: si el dato no está en la nota, el criterio queda «sin información».
- Para quien quiera codificar: enfermedad renal crónica es N18 en la CIE-10.

## Precisiones
- VFG: los límites 30 y 59 cuentan. Si hay varias mediciones con fecha, vale la más reciente.
- Diálisis o trasplante: cuenta si la persona está en diálisis (hemodiálisis o peritoneodiálisis) o recibió un trasplante de riñón. No cuenta si solo se conversa, se evalúa o se prepara para el futuro.
- AINE: cuenta el uso habitual, diario o casi diario. No cuentan el uso ocasional por unos días ni los AINE ya suspendidos.
- Expectativa de vida: la estima el médico tratante y debe estar escrita en la nota (por ejemplo, una enfermedad terminal o cuidados paliativos). Si la nota no dice nada al respecto, queda «sin información».

## Cómo suelen aparecer en una nota (ejemplos)
- Edad: «paciente de 63 años».
- Diagnóstico: «enfermedad renal crónica diagnosticada en 2021», también «ERC etapa 3b desde 2021».
- VFG: «VFG 42 mL/min».
- Diálisis o trasplante: «no está en diálisis», «sin trasplante renal».
- AINE: «no usa AINE» o una lista de medicamentos con o sin ibuprofeno, naproxeno, diclofenaco u otro.
- Expectativa de vida: «sin enfermedades que limiten su expectativa de vida a corto plazo».

## Etiquetas
Para cada criterio: cumple, no_cumple, sin_info o no_aplica. En las exclusiones, «cumple» significa que la exclusión se da (por ejemplo, aine = cumple quiere decir que usa AINE de forma crónica).
Fecha de referencia: 16-12-2026.
