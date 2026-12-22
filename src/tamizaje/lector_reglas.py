"""Lector de reglas: un lector por clase de verificación, armado solo con el archivo del estudio.

El código no conoce ningún criterio: todo lo específico (términos, sinónimos, límites, equivalentes)
sale del YAML. Aquí solo hay conocimiento general del español clínico: negaciones, señales de duda,
fechas y listas de medicamentos.

Una lectura es **firme** si la encontró un término o un equivalente del archivo y no hay señales de
duda; es **flexible** si la encontró un sinónimo o hay duda. Sin modelo, una lectura flexible termina
en `sin_info` con duda (ver `decision`).
"""

import calendar
from functools import cache
import re
import unicodedata
from datetime import date

from tamizaje.estudio import Criterio
from tamizaje.modelos import Lectura, Oracion
from tamizaje.oraciones import dividir

# --- Conocimiento general del idioma (no de un estudio) ---------------------------------------
NEGACION_ANTES = re.compile(r"\b(no|sin|niega|nunca|ni)\b|(?<!\w)s/")  # «s/tabaco» = sin tabaco
# La negación cae sobre un examen o un registro, no sobre la condición: «sin test de VIH».
NEGACION_DE_EXAMEN = re.compile(r"(?:\b(?:no|sin)\s+(?:\w+\s+)?|(?<!\w)s/)(test|examen|prueba|registro|datos?|informacion)\b")
NEGACION_DESPUES = re.compile(r"^\W*(?:\w+\W+){0,2}?(negativ[oa]s?|descartad[oa]s?|ausente)\b")
DUDA = re.compile(
    r"\b(meta|objetivo|previ[oa]s?|anterior(?:es)?|madre|padre|herman[oa]s?|hij[oa]s?|abuel[oa]s?|"
    r"familiar(?:es)?|espos[oa]|suspendid[oa]s?|suspende|propuest[oa]|propone|rechaz\w*|pendiente|"
    r"prefiere|sospecha|posible|probable|invitad[oa]|conversa|plantea|considera\w*|ofrece)\b"
)
ACTUAL = re.compile(r"\b(actualmente|en curso|activ[oa]|vigente|hoy)\b")
LISTA_MEDICAMENTOS = re.compile(r"^\s*(medicamentos|farmacos|tratamiento(?: actual)?|indicaciones)\s*:")
# Un número antes del término que es una duración, no el valor: «hace 10 años», «10 años de evolución».
DURACION_ANTES = re.compile(r"\b(hace|desde|durante|por|tras|hasta|ultim[oa]s|unos|unas)\s+$")
DURACION_DESPUES = re.compile(r"^\s+(de evolucion|de diagnostico|de antiguedad|atras)\b")
MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}
_MES = "|".join(MESES)
FECHA_DIA = re.compile(rf"\b(\d{{1,2}}) de ({_MES}) de (\d{{4}})\b")
FECHA_MES = re.compile(rf"\b({_MES}) (?:de |del )?(\d{{4}})\b")
FECHA_ANIO = re.compile(r"\b((?:19|20)\d{2})\b")
NUMERO = r"(\d+(?:[.,]\d+)?)"
# Fechas de un examen, que no son su valor: «del 3 de marzo de 2026», «(03-03-2026)», «03/03», «de marzo 2026», «en 2025».
FECHA_DE_EXAMEN = re.compile(
    rf"[(\[]?\s*(?:\b(?:con fecha|de fecha|fecha|del|de|al|el|en)\s+)*"
    rf"(?:\b\d{{1,2}}[/-]\d{{1,2}}[/-](?:\d{{4}}|\d{{2}})\b|\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b\d{{1,2}}[/-](?:19|20)\d{{2}}\b"
    rf"|\b\d{{1,2}}/(?:0?[1-9]|1[0-2])\b"
    rf"|\b(?:\d{{1,2}} de )?(?:{_MES})(?: (?:de |del )?(?:19|20)\d{{2}})?\b"
    rf"|(?<=\b(?:de|en) )(?:19|20)\d{{2}}\b)\s*[)\]]?"
)


@cache
def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, con el mismo largo, para que las posiciones sigan valiendo."""
    return "".join(unicodedata.normalize("NFD", c)[0] for c in texto.lower())


@cache
def patron(frase: str) -> re.Pattern:
    """Frase del archivo → regex que tolera plurales, mayúsculas, tildes y espacios."""
    palabras = [re.escape(normalizar(p)) + r"(?:s|es)?" for p in frase.split()]
    return re.compile(r"(?<!\w)" + r"\s+".join(palabras) + r"(?!\w)")


# --- Fechas ---------------------------------------------------------------------------------
def restar_meses(d: date, meses: int) -> date:
    total = d.year * 12 + d.month - 1 - meses
    anio, mes = divmod(total, 12)
    mes += 1
    return date(anio, mes, min(d.day, calendar.monthrange(anio, mes)[1]))


def buscar_fecha(texto: str) -> tuple[date, date, str] | None:
    """Primera fecha del texto como intervalo [inicio, fin]: un día, un mes o un año."""
    candidatos = []
    if m := FECHA_DIA.search(texto):
        d = date(int(m[3]), MESES[m[2]], int(m[1]))
        candidatos.append((m.start(), d, d, m[0]))
    if m := FECHA_MES.search(texto):
        a, me = int(m[2]), MESES[m[1]]
        candidatos.append((m.start(), date(a, me, 1), date(a, me, calendar.monthrange(a, me)[1]), m[0]))
    if m := FECHA_ANIO.search(texto):
        a = int(m[1])
        candidatos.append((m.start() + 0.5, date(a, 1, 1), date(a, 12, 31), m[0]))  # el año suelto pierde ante «mes de año»
    if not candidatos:
        return None
    _, ini, fin, txt = min(candidatos, key=lambda c: (c[0], -len(c[3])))
    return ini, fin, txt


# --- Lectura de una oración según la clase ---------------------------------------------------
def _rango(c: Criterio, norm: str, m: re.Match) -> Lectura | None:
    """None si esta aparición del término no trae el valor buscado (por ejemplo, es una duración)."""
    v, despues = c.verificacion, norm[m.end() :]
    if v.numero_antes:
        n = re.search(NUMERO + r"\s*$", norm[: m.start()])
        if n and (DURACION_ANTES.search(norm[: n.start()]) or DURACION_DESPUES.search(despues)):
            return None
        comparador = False
    else:
        despues = FECHA_DE_EXAMEN.sub(" ", despues)
        n = re.match(r"^[\s:=]*(?:[a-z]+\s+){0,2}?([<>≤≥]\s*)?" + NUMERO, despues)
        comparador = bool(n and n.group(1))
    if not n:
        return Lectura(estado="sin_info", nota="sin valor")
    texto_valor = n.group(n.lastindex)
    valor = float(texto_valor.replace(",", "."))
    if v.incluye_limites:
        dentro = (v.minimo is None or valor >= v.minimo) and (v.maximo is None or valor <= v.maximo)
    else:
        dentro = (v.minimo is None or valor > v.minimo) and (v.maximo is None or valor < v.maximo)
    lectura = Lectura(estado="cumple" if dentro else "no_cumple", valor=texto_valor, firme=True)
    if comparador:
        lectura.firme, lectura.duda, lectura.nota = False, True, "valor con comparador"
    elif v.unidad and len(re.findall(NUMERO + r"\s*" + re.escape(normalizar(v.unidad)), despues)) > 1:
        lectura.firme, lectura.duda, lectura.nota = False, True, "varios valores en la oración"
    return lectura


def _antiguedad(c: Criterio, norm: str, m: re.Match, ref: date) -> Lectura:
    fecha = buscar_fecha(norm[m.end() :]) or buscar_fecha(norm)
    if not fecha:
        return Lectura(estado="sin_info", nota="sin fecha")
    ini, fin, txt = fecha
    limite = restar_meses(ref, c.verificacion.minimo_meses or 0)
    if fin <= limite:
        return Lectura(estado="cumple", valor=txt, firme=True)
    if ini > limite:
        return Lectura(estado="no_cumple", valor=txt, firme=True)
    return Lectura(estado="sin_info", valor=txt, nota=f"la fecha cruza el {limite:%d-%m-%Y}", indecidible=True)


def _presencia(c: Criterio, norm: str, m: re.Match, ref: date) -> Lectura:
    antes = re.split(r"[,:;()]", norm[: m.start()])[-1]
    despues = re.split(r"[,;()]", norm[m.end() :])[0]
    if NEGACION_DE_EXAMEN.search(" ".join(antes.split()[-5:])):
        return Lectura(estado="sin_info", nota="se niega el examen, no la condición")
    if NEGACION_ANTES.search(" ".join(antes.split()[-5:])) or NEGACION_DESPUES.search(despues):
        return Lectura(estado="no_cumple", firme=True)
    ventana = c.verificacion.ventana_meses
    if ventana is None:
        return Lectura(estado="cumple", firme=True)
    if ACTUAL.search(norm):
        return Lectura(estado="cumple", firme=True, nota="actual")
    fecha = buscar_fecha(norm)
    if not fecha:
        return Lectura(estado="sin_info", nota="sin fecha")
    ini, fin, txt = fecha
    limite = restar_meses(ref, ventana)
    if fin < limite:
        return Lectura(estado="no_cumple", valor=txt, firme=True)
    if ini >= limite:
        return Lectura(estado="cumple", valor=txt, firme=True)
    return Lectura(estado="sin_info", valor=txt, nota=f"la fecha cruza el {limite:%d-%m-%Y}", indecidible=True)


def _leer_oracion(c: Criterio, oracion: Oracion, ref: date) -> Lectura | None:
    norm = normalizar(oracion.original)
    for frase in c.no_cuentan:
        norm = patron(frase).sub(lambda x: "#" * len(x[0]), norm)

    # Equivalentes: una persona dijo que esta frase significa este estado.
    for estado, frases in c.equivalentes.items():
        for frase in frases:
            if patron(frase).search(norm):
                duda = bool(DUDA.search(norm))
                return Lectura(estado=estado, oracion=oracion.id, firme=not duda, duda=duda, nota=f"equivale: {frase}")

    clase = c.verificacion.clase
    con_contexto = not c.contexto or any(re.search(r"(?<!\w)" + normalizar(x), norm) for x in c.contexto)
    for frases, de_termino in ((c.verificacion.terminos, True), (c.sinonimos, False)):
        for frase in sorted(frases, key=len, reverse=True):
            for m in patron(frase).finditer(norm):
                if clase == "abierto":  # lo decide solo el modelo
                    return None
                if not con_contexto:  # «estudio de orina»: el término aparece, pero en otro sentido
                    return Lectura(estado="sin_info", oracion=oracion.id, nota="término sin contexto")
                if clase == "rango_numerico":
                    lectura = _rango(c, norm, m)
                elif clase == "antiguedad":
                    lectura = _antiguedad(c, norm, m, ref)
                else:
                    lectura = _presencia(c, norm, m, ref)
                if lectura is None:
                    continue
                lectura.oracion = oracion.id
                if DUDA.search(norm):
                    lectura.firme, lectura.duda, lectura.nota = False, True, "señal de duda"
                elif not de_termino:
                    lectura.firme, lectura.nota = False, f"sinónimo: {frase}"
                return lectura
    return None


def leer_criterio(c: Criterio, oraciones: list[Oracion], ref: date) -> Lectura:
    lecturas = [l for o in oraciones if (l := _leer_oracion(c, o, ref))]
    if not lecturas and c.verificacion.lista_de_medicamentos:
        # Hay lista de medicamentos y el término no aparece en ella: no lo usa.
        lista = next((o for o in oraciones if LISTA_MEDICAMENTOS.search(normalizar(o.original))), None)
        if lista:
            return Lectura(estado="no_cumple", oracion=lista.id, firme=True, nota="no está en la lista de medicamentos")
    if not lecturas:
        return Lectura(estado="sin_info", nota="sin mención")
    concluyentes = [l for l in lecturas if l.estado != "sin_info"]
    estados = {l.estado for l in concluyentes}
    if len(estados) > 1:
        return Lectura(estado="sin_info", oracion=concluyentes[0].oracion, nota="lecturas contradictorias")
    if not concluyentes:
        return lecturas[0]
    elegida = next((l for l in concluyentes if l.firme), concluyentes[0])
    if len(concluyentes) < len(lecturas):  # otra mención no concluyente: no es firme
        elegida.firme = False
    return elegida


def leer_nota(criterios: list[Criterio], oraciones: list[Oracion], ref: date) -> dict[str, Lectura]:
    return {c.id: leer_criterio(c, oraciones, ref) for c in criterios}


def leer_frase(c: Criterio, frase: str, ref: date) -> Lectura:
    """Para validar los ejemplos del archivo: lee una frase suelta."""
    return leer_criterio(c, dividir(frase), ref)
