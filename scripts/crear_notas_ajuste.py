"""Escribe las 12 notas de ajuste de EST-01 (datos_dificiles/ajuste/). Todo es ficticio.

Cada nota parte de sus etiquetas verdaderas (convenciones de la spec, fecha de referencia 16-12-2026).
"""

import csv
from pathlib import Path

CARPETA = Path(__file__).resolve().parents[1] / "datos_dificiles" / "ajuste"
CRITERIOS = ["edad", "diagnostico", "hba1c", "embarazo", "renal", "insulina", "otro_estudio"]

# (id, paciente, sexo, médico, categoría, resultado, etiquetas, texto, evidencia, datos personales)
NOTAS = [
    ("AJU-01", "PAC-501", "1", "MED-03", "abreviadas", "candidato",
     "cumple cumple cumple no_aplica no_cumple no_cumple no_cumple",
     "Control DM2. Hombre 62 años. DM2 dg 2019, HTA. A1c 8.4 (oct-2026). Crea 1,0, TFG 72. "
     "Tto: metformina 850 c/12h, sitagliptina 100 mg/d, s/insulina. No participa en ensayos clínicos. "
     "Plan: control en 3 meses.",
     {"edad": "Hombre 62 años.", "diagnostico": "DM2 dg 2019, HTA.", "hba1c": "A1c 8.4 (oct-2026).",
      "renal": "Crea 1,0, TFG 72.", "insulina": "Tto: metformina 850 c/12h, sitagliptina 100 mg/d, s/insulina.",
      "otro_estudio": "No participa en ensayos clínicos."}, []),
    ("AJU-02", "PAC-502", "1", "MED-05", "abreviadas", "no_candidato",
     "cumple cumple cumple no_aplica cumple no_cumple no_cumple",
     "Paciente masculino de 68 años, DM2 desde 2015 e HTA. Seguimiento por nefrología por ERC et. 4, "
     "sin VFG reciente en ficha. HbA1c 8,1 % (septiembre 2026). Usa metformina en dosis ajustada y "
     "linagliptina 5 mg. No usa insulina. Niega participación en estudios clínicos.",
     {"edad": "Paciente masculino de 68 años, DM2 desde 2015 e HTA.",
      "diagnostico": "Paciente masculino de 68 años, DM2 desde 2015 e HTA.",
      "hba1c": "HbA1c 8,1 % (septiembre 2026).",
      "renal": "Seguimiento por nefrología por ERC et. 4, sin VFG reciente en ficha.",
      "insulina": "No usa insulina.", "otro_estudio": "Niega participación en estudios clínicos."}, []),
    ("AJU-03", "PAC-503", "2", "MED-02", "negaciones", "candidato",
     "cumple cumple cumple no_aplica no_cumple no_cumple no_cumple",
     "Control de diabetes. Paciente de 63 años con diabetes mellitus tipo 2 diagnosticada en mayo de 2017. "
     "HbA1c 9,2 % en noviembre. Función renal conservada, VFG 81 mL/min. Medicamentos: metformina 1000 mg "
     "c/12 h y dapagliflozina 10 mg. Se conversa sobre insulina basal por mal control; prefiere no iniciar "
     "por ahora y se intensifica dieta. No está en otros estudios.",
     {"edad": "Paciente de 63 años con diabetes mellitus tipo 2 diagnosticada en mayo de 2017.",
      "diagnostico": "Paciente de 63 años con diabetes mellitus tipo 2 diagnosticada en mayo de 2017.",
      "hba1c": "HbA1c 9,2 % en noviembre.", "renal": "Función renal conservada, VFG 81 mL/min.",
      "insulina": "Medicamentos: metformina 1000 mg c/12 h y dapagliflozina 10 mg.",
      "otro_estudio": "No está en otros estudios."}, []),
    ("AJU-04", "PAC-504", "1", "MED-01", "negaciones", "no_candidato",
     "cumple cumple cumple no_aplica no_cumple cumple no_cumple",
     "Hombre de 57 años, DM2 diagnosticada en 2012. Refiere que no ha dejado la Lantus 18 UI nocturna pese "
     "a las hipoglicemias. Hemoglobina glicosilada 8,3 % en octubre de 2026. VFG estimada 66 mL/min. "
     "No participa en otros estudios clínicos.",
     {"edad": "Hombre de 57 años, DM2 diagnosticada en 2012.",
      "diagnostico": "Hombre de 57 años, DM2 diagnosticada en 2012.",
      "hba1c": "Hemoglobina glicosilada 8,3 % en octubre de 2026.", "renal": "VFG estimada 66 mL/min.",
      "insulina": "Refiere que no ha dejado la Lantus 18 UI nocturna pese a las hipoglicemias.",
      "otro_estudio": "No participa en otros estudios clínicos."}, []),
    ("AJU-05", "PAC-505", "2", "MED-04", "numeros_enganosos", "candidato",
     "cumple cumple cumple no_cumple no_cumple no_cumple no_cumple",
     "Mujer de 48 años con DM2 diagnosticada en febrero de 2021. Meta de HbA1c < 7 %. Actual 8,9 % "
     "(noviembre de 2026). VFG 95 mL/min. Medicamentos: metformina 850 mg c/12 h, empagliflozina 25 mg. "
     "Sin insulina. Test de embarazo negativo. No participa en estudios clínicos.",
     {"edad": "Mujer de 48 años con DM2 diagnosticada en febrero de 2021.",
      "diagnostico": "Mujer de 48 años con DM2 diagnosticada en febrero de 2021.",
      "hba1c": "Actual 8,9 % (noviembre de 2026).", "embarazo": "Test de embarazo negativo.",
      "renal": "VFG 95 mL/min.", "insulina": "Sin insulina.",
      "otro_estudio": "No participa en estudios clínicos."}, []),
    ("AJU-06", "PAC-506", "1", "MED-06", "numeros_enganosos", "no_candidato",
     "cumple cumple no_cumple no_aplica no_cumple no_cumple no_cumple",
     "Paciente de 70 años, DM2 desde 2010, dislipidemia. HbA1c 8,8 % en marzo de 2026 y 7,1 % en noviembre "
     "de 2026, tras ajuste de tratamiento. VFG estimada 58 mL/min. Medicamentos: metformina 1000 mg c/12 h, "
     "glimepirida 2 mg. No usa insulina. No participa en otros estudios clínicos.",
     {"edad": "Paciente de 70 años, DM2 desde 2010, dislipidemia.",
      "diagnostico": "Paciente de 70 años, DM2 desde 2010, dislipidemia.",
      "hba1c": "HbA1c 8,8 % en marzo de 2026 y 7,1 % en noviembre de 2026, tras ajuste de tratamiento.",
      "renal": "VFG estimada 58 mL/min.", "insulina": "No usa insulina.",
      "otro_estudio": "No participa en otros estudios clínicos."}, []),
    ("AJU-07", "PAC-507", "2", "MED-02", "fechas", "no_candidato",
     "cumple cumple cumple no_aplica no_cumple no_cumple cumple",
     "Mujer de 66 años. Diabetes mellitus tipo 2 diagnosticada en junio de 2018. Participó en un ensayo "
     "clínico de un antihipertensivo hasta agosto de este año. HbA1c 8,0 %. VFG 74 mL/min. "
     "Medicamentos: metformina, sitagliptina. Sin insulina.",
     {"edad": "Mujer de 66 años.", "diagnostico": "Diabetes mellitus tipo 2 diagnosticada en junio de 2018.",
      "hba1c": "HbA1c 8,0 %.", "renal": "VFG 74 mL/min.", "insulina": "Sin insulina.",
      "otro_estudio": "Participó en un ensayo clínico de un antihipertensivo hasta agosto de este año."}, []),
    ("AJU-08", "PAC-508", "1", "MED-07", "otra_persona", "candidato",
     "cumple cumple cumple no_aplica no_cumple no_cumple no_cumple",
     "Hombre de 55 años con DM2 diagnosticada en abril de 2022. Antecedente familiar: madre usuaria de "
     "insulina por DM2. Medicamentos: metformina 1000 mg c/12 h. HbA1c 7,9 %. VFG 88 mL/min. "
     "No participa en estudios clínicos.",
     {"edad": "Hombre de 55 años con DM2 diagnosticada en abril de 2022.",
      "diagnostico": "Hombre de 55 años con DM2 diagnosticada en abril de 2022.",
      "hba1c": "HbA1c 7,9 %.", "renal": "VFG 88 mL/min.",
      "insulina": "Medicamentos: metformina 1000 mg c/12 h.",
      "otro_estudio": "No participa en estudios clínicos."}, []),
    ("AJU-09", "PAC-509", "2", "MED-03", "dato_faltante", "revisar",
     "cumple sin_info cumple no_aplica no_cumple no_cumple no_cumple",
     "Paciente mujer de 72 años, DM en control, HTA. HbA1c 8,2 %. VFG 61 mL/min. Medicamentos: metformina "
     "850 mg c/12 h, losartán 50 mg. No usa insulina. No participa en otros estudios clínicos.",
     {"edad": "Paciente mujer de 72 años, DM en control, HTA.", "hba1c": "HbA1c 8,2 %.",
      "renal": "VFG 61 mL/min.", "insulina": "No usa insulina.",
      "otro_estudio": "No participa en otros estudios clínicos."}, []),
    ("AJU-10", "PAC-510", "1", "MED-08", "numeros_enganosos", "revisar",
     "cumple cumple sin_info no_aplica no_cumple no_cumple no_cumple",
     "Hombre de 59 años. DM2 diagnosticada en enero de 2016. Trae exámenes: HbA1c 7,2 %; en otro informe sin "
     "fecha, HbA1c 8,1 %. VFG 79 mL/min. Medicamentos: metformina 1000 mg c/12 h. Sin insulina. "
     "No participa en estudios clínicos.",
     {"edad": "Hombre de 59 años.", "diagnostico": "DM2 diagnosticada en enero de 2016.",
      "renal": "VFG 79 mL/min.", "insulina": "Sin insulina.",
      "otro_estudio": "No participa en estudios clínicos."}, []),
    ("AJU-11", "PAC-511", "2", "MED-04", "datos_personales", "revisar",
     "cumple cumple cumple sin_info no_cumple no_cumple no_cumple",
     "Paciente Carolina Muñoz Leiva, 41 años, consulta por control de DM2 diagnosticada en octubre de 2019. "
     "Refiere atraso menstrual de 2 semanas, aún sin test de embarazo. HbA1c 8,5 %. VFG 102 mL/min. "
     "Medicamentos: metformina 850 mg c/12 h. Sin insulina. No participa en estudios clínicos. "
     "Contactar a la paciente al +56 9 5550 7781 para entregar resultados.",
     {"edad": "Paciente Carolina Muñoz Leiva, 41 años, consulta por control de DM2 diagnosticada en octubre de 2019.",
      "diagnostico": "Paciente Carolina Muñoz Leiva, 41 años, consulta por control de DM2 diagnosticada en octubre de 2019.",
      "hba1c": "HbA1c 8,5 %.", "renal": "VFG 102 mL/min.", "insulina": "Sin insulina.",
      "otro_estudio": "No participa en estudios clínicos."},
     [("nombre", "Carolina Muñoz Leiva"), ("telefono", "+56 9 5550 7781")]),
    ("AJU-12", "PAC-512", "1", "MED-09", "datos_personales", "revisar",
     "cumple cumple cumple no_aplica no_cumple sin_info no_cumple",
     "Hombre de 64 años, RUT 14.582.331-0, DM2 diagnosticada en marzo de 2014. Acude acompañado de su hija "
     "Paula Reyes Soto, quien maneja los controles. HbA1c 9,4 % (diciembre de 2026). VFG estimada 54 mL/min. "
     "No participa en estudios clínicos. Se solicita traer la lista de medicamentos al próximo control.",
     {"edad": "Hombre de 64 años, RUT 14.582.331-0, DM2 diagnosticada en marzo de 2014.",
      "diagnostico": "Hombre de 64 años, RUT 14.582.331-0, DM2 diagnosticada en marzo de 2014.",
      "hba1c": "HbA1c 9,4 % (diciembre de 2026).", "renal": "VFG estimada 54 mL/min.",
      "otro_estudio": "No participa en estudios clínicos."},
     [("rut", "14.582.331-0"), ("nombre", "Paula Reyes Soto")]),
]


def dv_rut(cuerpo: str) -> str:
    s, m = 0, 2
    for d in reversed(cuerpo):
        s += int(d) * m
        m = 2 if m == 7 else m + 1
    r = 11 - s % 11
    return {11: "0", 10: "K"}.get(r, str(r))


def main() -> None:
    CARPETA.mkdir(parents=True, exist_ok=True)
    with (CARPETA / "notas.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["nota_id", "paciente_id", "tipo_identificador", "sexo_biologico_codigo", "medico_id", "texto"])
        for n in NOTAS:
            w.writerow([n[0], n[1], "7", n[2], n[3], n[7]])
    with (CARPETA / "etiquetas.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["nota_id", "resultado", *CRITERIOS, "categoria"])
        for n in NOTAS:
            w.writerow([n[0], n[5], *n[6].split(), n[4]])
    with (CARPETA / "evidencia.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["nota_id", "criterio", "cita"])
        for n in NOTAS:
            for k, cita in n[8].items():
                w.writerow([n[0], k, cita])
    with (CARPETA / "datos_personales.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["nota_id", "tipo", "valor"])
        for n in NOTAS:
            for tipo, valor in n[9]:
                w.writerow([n[0], tipo, valor])

    # Comprobaciones: R4, citas y datos literales, evidencia para todo criterio concluyente, RUT inválido.
    for n in NOTAS:
        est = dict(zip(CRITERIOS, n[6].split()))
        incl, excl = CRITERIOS[:3], CRITERIOS[3:]
        if any(est[k] == "no_cumple" for k in incl) or any(est[k] == "cumple" for k in excl):
            r = "no_candidato"
        elif "sin_info" in est.values():
            r = "revisar"
        else:
            r = "candidato"
        assert r == n[5], (n[0], r)
        assert set(n[8]) == {k for k, v in est.items() if v not in ("sin_info", "no_aplica")}, n[0]
        assert all(c in n[7] for c in n[8].values()), n[0]
        assert all(v in n[7] for _, v in n[9]), n[0]
        for tipo, valor in n[9]:
            if tipo == "rut":
                cuerpo, dv = valor.replace(".", "").split("-")
                assert dv_rut(cuerpo) != dv.upper(), f"{n[0]}: el RUT es válido"
        palabras = len(n[7].split())
        assert 30 <= palabras <= 200, (n[0], palabras)
    print(f"{len(NOTAS)} notas en {CARPETA}")


if __name__ == "__main__":
    main()
