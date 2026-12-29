# Entiende frases como "recuérdame mañana a las 9 llamar a mamá"
# Las fechas las calcula el código, no la IA, para que no se invente nada
import re
from datetime import date, datetime, timedelta
from gastos import DIAS

EJEMPLO = "Ejemplo: recuérdame mañana a las 9 llamar a mamá"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


# Minúsculas, sin tildes y con n en vez de ñ, sin cambiar la longitud del texto
def limpio(texto):
    return texto.lower().translate(str.maketrans("áéíóúüñ", "aeiouun"))


UNIDADES = {"un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
            "siete": 7, "ocho": 8, "nueve": 9}
OTROS = {"diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16,
         "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiuno": 21, "veintiun": 21,
         "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26,
         "veintisiete": 27, "veintiocho": 28, "veintinueve": 29}
DECENAS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70,
           "ochenta": 80, "noventa": 90}
CENTENAS = {"cien": 100, "ciento": 100, "doscientos": 200, "trescientos": 300, "cuatrocientos": 400,
            "quinientos": 500, "seiscientos": 600, "setecientos": 700, "ochocientos": 800,
            "novecientos": 900}


def alternativas(*diccionarios):
    palabras = [p for d in diccionarios for p in d]
    return "|".join(sorted(palabras, key=len, reverse=True))


# "treinta y cinco", "ciento veinte", "seis"
NUMERO = re.compile(
    r"\b(?:(?:{c})(?: (?:{o}|(?:{d})(?: y (?:{u}))?|(?:{u})))?|(?:{d})(?: y (?:{u}))?|{o}|{u})\b".format(
        c=alternativas(CENTENAS), d=alternativas(DECENAS), o=alternativas(OTROS), u=alternativas(UNIDADES)))
ANTES = re.compile(r"(?:\ba las|\ba la|\ben|\bdentro de|\bel dia|\bel|pagado|gastado|cobrado|ingresado"
                   r"|fueron|son) $")
DESPUES = re.compile(r"^ (?:euros?|pavos?|pelas?|napos?|minutos?|horas?|dias?|semanas?"
                     r"|de (?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre))\b")


# Pasa a cifras los números escritos, solo cuando son horas, fechas o dinero
def cifras(texto):
    plano = limpio(texto)
    for r in reversed(list(NUMERO.finditer(plano))):
        antes, despues = plano[:r.start()], plano[r.end():]
        solo = not antes.strip() and not despues.strip(" .!")
        if r[0] in ("un", "una", "uno"):
            vale = (re.search(r"\ba la $", antes) or DESPUES.search(despues))  # "en una pizza" no es un 1
        else:
            vale = solo or ANTES.search(antes) or DESPUES.search(despues)
        if not vale:
            continue
        valor = sum(UNIDADES.get(p) or OTROS.get(p) or DECENAS.get(p) or CENTENAS.get(p) or 0
                    for p in r[0].split())
        texto = texto[:r.start()] + str(valor) + texto[r.end():]
    return texto


class Frase:
    def __init__(self, texto):
        self.texto = texto
        self.plano = limpio(texto)

    # Busca un patrón y, si aparece, lo quita de la frase
    def sacar(self, patron):
        r = re.search(patron, self.plano)
        if r:
            a, b = r.span()
            self.texto = self.texto[:a] + " " + self.texto[b:]
            self.plano = self.plano[:a] + " " + self.plano[b:]
        return r


def numero(palabra):
    return 1 if palabra in ("un", "una") else int(palabra)


def crear_fecha(anio, mes, dia):
    try:
        return date(anio, mes, dia)
    except ValueError:
        raise ValueError("Esa fecha no existe.")


# Devuelve (fecha, hora, texto, momento) o lanza ValueError con el mensaje para ti
def entender(resto, ahora):
    f = Frase(cifras(resto))
    hoy = ahora.date()
    fecha = hora = momento = None

    # "en 20 minutos", "dentro de 2 horas", "en media hora"
    r = f.sacar(r"\b(?:en|dentro de) (media hora|un cuarto de hora|(\d{1,3}|un|una) (minutos?|min|horas?))\b")
    if r:
        if r[1] == "media hora":
            salto = timedelta(minutes=30)
        elif r[1] == "un cuarto de hora":
            salto = timedelta(minutes=15)
        elif r[3].startswith("h"):
            salto = timedelta(hours=numero(r[2]))
        else:
            salto = timedelta(minutes=numero(r[2]))
        momento = (ahora + salto + timedelta(seconds=59)).replace(second=0, microsecond=0)
        fecha, hora = momento.date(), momento.strftime("%H:%M")
    else:
        # La hora: "a las 9", "a las 9:30", "a las 5 y media de la tarde"
        franja = None
        r = f.sacar(r"\ba (?:las|la) (\d{1,2})(?:[:.h](\d{2}))?(?: h\b)?"
                    r"( y media| y cuarto| menos cuarto)?"
                    r"(?: (?:de|por) (?:la )?(manana|tarde|noche))?(?!\w)")
        h = m = None
        if r:
            h, m, franja = int(r[1]), int(r[2] or 0), r[4]
            if h > 23 or m > 59:
                raise ValueError("Esa hora no existe.")
            con_cero = r[1].startswith("0")

        # El día
        dias = [limpio(d) for d in DIAS]
        r2 = f.sacar(r"\b(?:en|dentro de) (\d{1,3}|un|una) (dias?|semanas?)\b")
        if r2:
            fecha = hoy + timedelta(days=numero(r2[1]) * (7 if r2[2].startswith("semana") else 1))
        if not fecha and f.sacar(r"\bpasado manana\b"):
            fecha = hoy + timedelta(days=2)
        if not fecha:
            r2 = f.sacar(r"\b(?:el )?(?:dia )?(\d{1,2})(?:/(\d{1,2})| de (%s))(?:/(\d{4})| de (\d{4}))?\b" % "|".join(MESES))
            if r2:
                mes = int(r2[2]) if r2[2] else MESES.index(r2[3]) + 1
                anio = int(r2[4] or r2[5] or hoy.year)
                fecha = crear_fecha(anio, mes, int(r2[1]))
                if fecha < hoy and not (r2[4] or r2[5]):
                    fecha = crear_fecha(anio + 1, mes, int(r2[1]))
        if not fecha:
            r2 = f.sacar(r"\bel dia (\d{1,2})\b")
            if r2:
                # "el día 5": el próximo día 5 que exista
                for salto in range(0, 62):
                    if (hoy + timedelta(days=salto)).day == int(r2[1]):
                        fecha = hoy + timedelta(days=salto)
                        break
                else:
                    raise ValueError("Esa fecha no existe.")
        if not fecha:
            r2 = f.sacar(r"\bel (?:proximo )?(%s)\b(?: que viene)?" % "|".join(dias))
            if r2:
                faltan = (dias.index(r2[1]) - hoy.weekday()) % 7 or 7
                fecha = hoy + timedelta(days=faltan)
        if not fecha:
            r2 = f.sacar(r"\besta (manana|tarde|noche)\b")
            if r2:
                fecha, franja = hoy, franja or r2[1]
        if not fecha and f.sacar(r"\bhoy\b"):
            fecha = hoy
        if not fecha:
            r2 = f.sacar(r"(?<!la )\bmanana\b")
            if r2:
                fecha = hoy + timedelta(days=1)
        r2 = f.sacar(r"\bpor la (manana|tarde|noche)\b")
        if r2:
            franja = franja or r2[1]

        if h is not None:
            if franja in ("tarde", "noche") and h < 12:
                h += 12
            elif franja == "noche" and h == 12:
                h = 0
            elif franja is None and not con_cero and 1 <= h <= 6:
                h += 12  # "a las 5" son las 17:00
            resta = 0
            if r[3] == " y media":
                m = 30
            elif r[3] == " y cuarto":
                m = 15
            elif r[3] == " menos cuarto":
                resta = 15
            reloj = datetime(2000, 1, 1, h, m) - timedelta(minutes=resta)
            hora = reloj.strftime("%H:%M")
            if fecha is None:
                fecha = hoy
                if datetime.combine(hoy, reloj.time()) <= ahora:
                    fecha = hoy + timedelta(days=1)
            momento = datetime.combine(fecha, reloj.time())

    if fecha is None:
        raise ValueError("¿Cuándo? " + EJEMPLO)
    if fecha < hoy or (momento and momento <= ahora):
        raise ValueError("Ese momento ya ha pasado.")

    texto = " ".join(f.texto.split()).strip(" ,.;:")
    texto = re.sub(r"^(?:(?:de que|de|que)\b[ ,]*)+", "", texto, flags=re.I).strip(" ,.;:")
    if not texto:
        raise ValueError("¿Qué te recuerdo? " + EJEMPLO)
    return fecha, hora, texto, momento
