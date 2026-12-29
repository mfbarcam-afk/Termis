# Habla con tu hoja: gastos, ingresos y recordatorios
import json, re, urllib.request
from datetime import date, datetime, timedelta
from config import CLAVE, DATOS as CARPETA, URL

CATEGORIAS = ["comida", "transporte", "ocio", "estudios",
              "ropa", "salud", "hogar", "otros"]


# Envía datos a tu hoja y devuelve lo que contesta
def enviar(datos):
    datos["clave"] = CLAVE
    peticion = urllib.request.Request(
        URL, json.dumps(datos).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(peticion, timeout=60) as r:
        return r.read().decode()


# Decide qué hacer según la orden que escribes
def apuntar(texto):
    partes = texto.split()
    orden = partes[0].lower()

    if orden in ("/semana", "/mes"):
        return pedir_texto({"accion": "resumen", "periodo": orden[1:]})
    if orden == "/borrar":
        return pedir_texto({"accion": "borrar"})
    if orden == "/hoy":
        return pedir_texto({"accion": "hoy"})
    if orden == "/presupuesto":
        return pedir_texto({"accion": "presupuesto"})

    if orden == "/recordar":
        return recordar(texto, datetime.now())
    if orden == "/recordatorios":
        return pedir_recordatorio({"accion": "listar"})
    if orden == "/quitar":
        if len(partes) != 2 or not partes[1].isdigit():
            return "Formato: /quitar 2 (el número sale en /recordatorios)"
        return pedir_recordatorio({"accion": "quitar", "numero": int(partes[1])})

    ejemplo = "/gasto 12,50 comida pizza" if orden == "/gasto" else "/ingreso 300 beca"
    if len(partes) < 3:
        return "Formato: " + ejemplo

    # Convierte la cantidad en número (admite coma)
    try:
        importe = float(partes[1].replace(",", "."))
    except ValueError:
        return "El importe no es un número."
    if not 0 < importe < 1000000:
        return "Importe no válido."

    if orden == "/gasto":
        categoria = partes[2].lower()
        if categoria not in CATEGORIAS:
            return "Categoría no válida. Usa: " + ", ".join(CATEGORIAS)
        concepto = " ".join(partes[3:])
    else:
        categoria = ""
        concepto = " ".join(partes[2:])

    respuesta = enviar({"tipo": orden[1:].capitalize(), "importe": importe,
                        "concepto": concepto, "categoria": categoria})
    lineas = respuesta.split("\n")
    if lineas[0] != "OK":
        return "No se ha apuntado. Revisa la clave y la dirección."
    mensaje = f"Apuntado: {orden[1:].capitalize()} de {importe:.2f} € ({categoria or concepto})"
    # Si la hoja manda un aviso de presupuesto, se añade debajo
    return "\n".join([mensaje] + lineas[1:])


# Pide a la hoja un texto (resumen, borrado...) y lo devuelve
def pedir_texto(datos):
    respuesta = enviar(datos)
    if respuesta.lstrip().startswith("<") or not respuesta.strip():
        return "La hoja no ha podido hacerlo."
    return respuesta


DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
AYUDA = ("Formato:\n/recordar 18:00 llamar a mamá\n/recordar mañana 9:30 entregar trabajo\n"
         "/recordar 15/01 10:00 examen\n/recordar mañana comprar pan")


# Entiende "/recordar [hoy|mañana|15/01] [18:00] texto"
def leer_recordatorio(orden, ahora):
    palabras = orden.split()[1:]
    hoy = ahora.date()
    fecha = None
    hora = None

    if palabras:
        primera = palabras[0].lower()
        con_barra = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?", primera)
        if primera == "hoy":
            fecha = hoy
        elif primera in ("mañana", "manana"):
            fecha = hoy + timedelta(days=1)
        elif con_barra:
            dia, mes, anio = con_barra.groups()
            try:
                if anio:
                    fecha = date(int(anio) + (2000 if len(anio) == 2 else 0), int(mes), int(dia))
                else:
                    fecha = date(hoy.year, int(mes), int(dia))
                    if fecha < hoy:
                        fecha = date(hoy.year + 1, int(mes), int(dia))
            except ValueError:
                raise ValueError("Esa fecha no existe.")
        if fecha:
            palabras = palabras[1:]

    # Admite "a las 9:30"
    if len(palabras) > 2 and palabras[0].lower() == "a" and palabras[1].lower() in ("las", "la"):
        if re.fullmatch(r"\d{1,2}[:.]\d{2}", palabras[2]):
            palabras = palabras[2:]

    if palabras:
        reloj = re.fullmatch(r"(\d{1,2})[:.](\d{2})", palabras[0])
        if reloj:
            h, m = int(reloj.group(1)), int(reloj.group(2))
            if h > 23 or m > 59:
                raise ValueError("Esa hora no existe.")
            hora = f"{h:02d}:{m:02d}"
            palabras = palabras[1:]

    texto = " ".join(palabras)
    if not texto or (fecha is None and hora is None):
        raise ValueError(AYUDA)

    momento = None
    if hora:
        h, m = map(int, hora.split(":"))
        if fecha is None:
            fecha = hoy
            if datetime(hoy.year, hoy.month, hoy.day, h, m) <= ahora:
                fecha = hoy + timedelta(days=1)
        momento = datetime(fecha.year, fecha.month, fecha.day, h, m)
    if fecha < hoy or (momento and momento <= ahora):
        raise ValueError("Ese momento ya ha pasado.")
    return fecha, hora, texto, momento


def recordar(orden, ahora):
    try:
        fecha, hora, texto, momento = leer_recordatorio(orden, ahora)
    except ValueError as error:
        return str(error)
    return guardar(fecha, hora, texto, momento, ahora)


# Escribe el recordatorio en la hoja y devuelve la confirmación
def guardar(fecha, hora, texto, momento, ahora):
    respuesta = pedir_recordatorio(
        {"accion": "recordar", "fecha": fecha.isoformat(), "hora": hora or "", "texto": texto})
    if respuesta != "OK":
        return respuesta

    cuando = f"{DIAS[fecha.weekday()]} {fecha:%d/%m/%Y}"
    if not momento:
        return f"Anotado: {cuando}, {texto}.\nSin hora: sale en el parte de ese día y en /hoy."
    avisos = [momento - timedelta(minutes=n) for n in (60, 15, 0)]
    futuros = [a.strftime("%H:%M") for a in avisos if a > ahora]
    if futuros:
        detalle = "Te aviso a las " + (", ".join(futuros[:-1]) + " y " if len(futuros) > 1 else "") + futuros[-1]
    else:
        detalle = "Te aviso en un momento"
    return f"Anotado: {cuando} a las {hora}, {texto}.\n{detalle}."


# Habla con la hoja y avisa al avisador de que hay cambios
def pedir_recordatorio(datos):
    respuesta = pedir_texto(datos)
    if respuesta == "Orden desconocida":
        return "La hoja está sin actualizar. Publica la versión nueva del Apps Script."
    if datos["accion"] != "listar":
        (CARPETA / "refrescar").touch()
    return respuesta
