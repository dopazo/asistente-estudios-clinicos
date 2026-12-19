# Enmascarador de nombres: hipótesis (escrita antes de ejecutar, 18-12-2026)

**Pregunta:** ¿qué modelo local oculta todos los nombres de las notas sin tapar texto clínico?

**Candidatos:** DeTars-PII, GLiNER2-PII y BSC MEDDOCAN. Solo se usan sus detecciones de nombres: correos, teléfonos y RUT siguen con expresiones regulares.

**Datos:** las 10 notas oficiales con datos personales (10 nombres) y las 12 de ajuste (2 nombres), más las 72 notas para medir lo que se tapa de más. Las notas de prueba no se usan.

**Regla de elección (spec, sección 5):** gana el que filtre cero nombres; con empate, el que oculte menos texto de más. Con tan pocos nombres, un modelo con cero filtraciones aquí no garantiza cero en notas reales.

**Hipótesis:**
- DeTars-PII y GLiNER2-PII no filtran ningún nombre: están entrenados para PII multilingüe.
- BSC MEDDOCAN tapa más de la cuenta, porque está entrenado para anonimizar historias clínicas completas (incluye familiares, profesiones y centros de salud), y puede tapar palabras como «madre» o «hija», que el asistente necesita para saber de quién se habla.
- Ninguno tapa términos clínicos como «HbA1c», «Lantus» o «metformina».
