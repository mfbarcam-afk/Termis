# El asistente: entiende lo que dices, pregunta antes de guardar y contesta
# 1) Lo claro lo resuelve el código, al instante
# 2) Lo demás se lo pregunta a la IA del móvil
import json, re, urllib.request
import entreno, estudio, habitos, prediccion
from datetime import date, datetime, timedelta
from config import MODELO
from gastos import CARPETA, CATEGORIAS, DIAS, apuntar, guardar, pedir_texto
from frases import cifras, entender, limpio

PENDIENTE = CARPETA / "pendiente.json"  # lo que espera tu respuesta
ERRORES = CARPETA / "errores.txt"       # lo que entendió mal, para mejorarlo
CHARLA = CARPETA / "charla.json"        # los últimos mensajes de la charla
MEMORIA = timedelta(minutes=30)
CADUCA = timedelta(minutes=10)

# ---------- patrones (escritos sin tildes y con n en vez de ñ) ----------
AGENDA = re.compile(r"\b(?:que (?:me toca|tengo que hacer|tengo para|hay para)(?: hoy)?|que tengo hoy|algo para hoy)\W*$")
DINERO = re.compile(r"\bcomo voy (?:este mes|esta semana|de (?:dinero|pasta))|\btan ties[oa]\b|\bestoy (?:muy )?ties[oa]\b"
                    r"|\bcuanto (?:dinero |pasta )?(?:me queda|llevo gastado|he gastado|me he gastado)")
RECORDAR = re.compile(r"\b(?:recuerdame|(?<!me )(?<!te )recuerda|apunta(?=\W+que\b)|acuerdate|apuntate|apuntalo|avisame"
                      r"|ponme un recordatorio|(?:me )?tengo que acordar(?:me)?|no me dejes olvidar|que no se me olvide)\b")
GASTO = re.compile(r"\b(?:me han crujido|me he fundido|me he comprado|he comprado|me he gastado|he gastado|he pagado"
                   r"|me he dejado|me ha costado|me han cobrado|han volado)\b")
INGRESO = re.compile(r"\b(?:he cobrado|me han dado|me han ingresado|he ganado|me han pagado|he recibido"
                     r"|me han hecho (?:el |un )?bizum|me ha(?:n)? soltado)\b")
# Con estos, si no dices cantidad, te la pregunta
PIDE_IMPORTE = ("he pagado", "he gastado", "me he gastado", "he cobrado", "me han ingresado")
BIZUM = re.compile(r"\bme (?:tienen|tiene|van|va) (?:que|de|a) (?:hacer|pasar) (?:el |un )?bizum\b|\bme deben (?:el )?bizum\b")

NUMEROS = {"un": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
           "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
           "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20,
           "veinticinco": 25, "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60,
           "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100}
MONEDA = r"(?:euros?\b|€|pavos?\b|pelas?\b|napos?\b)"

PALABRAS = {
    "comida": "pizza comida comer cena desayuno hamburguesa kebab supermercado mercadona cafe bocadillo",
    "transporte": "bus autobus metro tren gasolina taxi uber bici patinete parking taller",
    "ocio": "fiesta cine copas bar discoteca concierto cerveza cervezas juego ocio",
    "estudios": "libro libros fotocopias apuntes matricula academia carrera estudios",
    "ropa": "camiseta pantalon pantalones zapatillas sudadera chaqueta ropa",
    "salud": "gimnasio gym farmacia medico dentista fisio medicina salud",
    "hogar": "alquiler luz agua internet piso detergente casa hogar",
}


def buscar_categoria(plano):
    encontradas = [(r.start(), categoria)
                   for categoria, palabras in PALABRAS.items()
                   for r in re.finditer(r"\b(?:%s)\b" % palabras.replace(" ", "|"), plano)]
    return min(encontradas)[1] if encontradas else "otros"


def a_numero(texto):
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", texto):
        texto = texto.replace(".", "")  # el punto separa los miles
    return float(texto.replace(",", "."))


# Devuelve (importe, trozo de la frase que ocupa) o (None, None)
def buscar_importe(plano):
    cifra = r"(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)"  # admite 1.200,50
    letra = r"\b(%s)\b" % "|".join(NUMEROS)
    for patron in (cifra + r"\s*" + MONEDA, letra + r"\s+" + MONEDA, r"(?<![\d:/])" + cifra + r"(?![\d:/])"):
        r = re.search(patron, plano)
        if r:
            valor = NUMEROS[r[1]] if r[1] in NUMEROS else a_numero(r[1])
            return valor, r.span()
    return None, None


# Lo que queda de la frase al quitar el verbo y la cantidad
def concepto_de(mensaje, plano, huecos):
    letras = list(mensaje)
    for a, b in sorted(huecos, reverse=True):
        letras[a:b] = " "
    texto = " ".join("".join(letras).split()).strip(" ,.;:!¡?¿")
    texto = re.sub(r"^(?:(?:en|de|del|por|una?|unos|unas|el|la|que|pero)\b\s*)+", "", texto, flags=re.I)
    texto = re.sub(r"(?:\s*\b(?:en|de|del|por))+$", "", texto, flags=re.I)
    return texto.strip(" ,.;:")


def euros(n):
    return f"{n:.2f} €".replace(".", ",")


def guardar_pendiente(datos, ahora):
    datos["creado"] = ahora.isoformat()
    PENDIENTE.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


def anotar_error(original, motivo):
    with ERRORES.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%d/%m %H:%M} | {original} | {motivo}\n")


DIA = re.compile(r"\bque (?:tengo|me toca|hay|hago)(?: que hacer)?(?: para)?(?: el)? "
                 r"(pasado manana|manana|lunes|martes|miercoles|jueves|viernes|sabado|domingo)\W*$")
SEMANA = re.compile(r"\bque (?:tengo|me toca|hay)(?: que hacer)?(?: para)? (?:esta semana|la semana que viene|estos dias)\W*$")
LISTA = re.compile(r"\b(?:que recordatorios|mis recordatorios|recordatorios (?:tengo|pendientes))\b")
QUITAR = re.compile(r"^\W*(?:(?:oye|jarvis)\W+)?(?:quita|borra|elimina|cancela)(?:me)?\b(.*)$", re.S)
OLVIDAR = re.compile(r"\b(?:olvida|borra) (?:la )?(?:charla|conversacion)\b")
SOBRAN = {"lo", "la", "el", "los", "las", "del", "de", "al", "a", "que", "mi", "un", "una", "recordatorio",
          "recordatorios", "aviso", "avisos", "por", "favor", "eso", "ese", "esa"}


PREGUNTA = re.compile(r"^\W*(?:y )?(?:que es|que son|que significa|por que|como funciona|como se|cual es|quien"
                      r"|explica|explicame|ponme un ejemplo|dame un ejemplo|cuentame)\b")


ESTUDIO = re.compile(r"^\W*(?:(?:oye|jarvis)\W+)?(?:estudio|(?:mi |el |ver |ensename el |dime el )?plan de estudio"
                     r"|que (?:estudio|tengo que estudiar|toca estudiar|me toca estudiar)(?: hoy| manana| esta semana)?)\W*$")


PREDICCION = re.compile(r"^\W*(?:(?:oye|jarvis)\W+)?(?:(?:ver |dame |hazme )?(?:la |mi |una )?prediccion(?: (?:del|de fin de) mes)?"
                        r"|(?:crees que )?(?:llego|llegare|voy a llegar) (?:a |al )?(?:fin|final) de mes"
                        r"|(?:me )?(?:llega|llegara) (?:el dinero |la pasta )?(?:para |hasta )?(?:el )?(?:fin|final) de mes"
                        r"|como (?:voy a acabar|acabare|acabo) (?:el )?mes)\W*$")


ENTRENO = re.compile(r"^\W*(?:(?:oye|jarvis)\W+)?(?:entreno|mi progreso|como voy (?:con|en) (?:el )?(?:deporte|entreno))\W*$")


HABITOS = re.compile(r"^\W*(?:(?:oye|jarvis)\W+)?(?:habitos|(?:ver |dime )?mis habitos|detective(?: de habitos)?)\W*$")


# De las preguntas sin contestar, primero la más reciente
def recientes(modulos):
    return sorted(modulos, key=lambda m: m.PREGUNTA.stat().st_mtime if m.PREGUNTA.exists() else 0, reverse=True)


# ---------- consultas y borrados ----------
def fecha_de(palabra, hoy):
    if palabra == "manana":
        return hoy + timedelta(days=1)
    if palabra == "pasado manana":
        return hoy + timedelta(days=2)
    dias = [limpio(d) for d in DIAS]
    return hoy + timedelta(days=(dias.index(palabra) - hoy.weekday()) % 7 or 7)


def ver_dia(fecha):
    respuesta = pedir_texto({"accion": "dia", "fecha": fecha.isoformat()})
    if respuesta == "Orden desconocida":
        return "La hoja está sin actualizar. Publica la versión nueva del Apps Script."
    return respuesta


# Los recordatorios pendientes, como los lista la hoja (sin el número)
def pendientes_hoja():
    lineas = pedir_texto({"accion": "listar"}).split("\n")
    return [r[1] for r in (re.match(r"\d+\. (.*)", linea) for linea in lineas) if r]


def proximos(ahora, dias=7):
    hasta = ahora.date() + timedelta(days=dias)
    lista = [d for d in pendientes_hoja() if datetime.strptime(d[:10], "%d/%m/%Y").date() <= hasta]
    if not lista:
        return "No tienes recordatorios en los próximos 7 días."
    return "Recordatorios de los próximos 7 días\n" + "\n".join(lista)


def resumen_domingo(ahora):
    return "\n\n".join(["Resumen del domingo",
                        pedir_texto({"accion": "resumen", "periodo": "semana"}),
                        pedir_texto({"accion": "presupuesto"}),
                        proximos(ahora)])


def pedir_quitar(resto, original, ahora):
    palabras = [p for p in re.findall(r"\w+", resto) if p not in SOBRAN]
    ultimo = "ultimo" in palabras or "ultima" in palabras
    if ultimo and "recordatorio" not in resto:
        respuesta = pedir_texto({"accion": "ultimo"})
        if not respuesta.startswith("Último"):
            return respuesta
        guardar_pendiente({"tipo": "borrar_ultimo", "original": original}, ahora)
        return respuesta + "\n¿Lo borro? Responde sí o no."
    if not palabras or ultimo:
        return "¿Qué quito? Por ejemplo: quita lo del dentista, o borra el último gasto."
    encontrados = [d for d in pendientes_hoja()
                   if all(re.search(rf"\b{p}", limpio(d)) for p in palabras)]
    if not encontrados:
        # "quítame una duda" no va de recordatorios
        if not re.search(r"\b(?:lo de|recordatorio|aviso)", resto):
            return charlar(original, ahora)
        return f"No encuentro ningún recordatorio con «{' '.join(palabras)}»."
    if len(encontrados) == 1:
        guardar_pendiente({"tipo": "quitar", "descripcion": encontrados[0], "original": original}, ahora)
        return f"¿Quito este? {encontrados[0]}\nResponde sí o no."
    guardar_pendiente({"tipo": "elegir", "opciones": encontrados, "original": original}, ahora)
    opciones = "\n".join(f"{i}. {d}" for i, d in enumerate(encontrados, 1))
    return f"Hay varios. ¿Cuál quito? Dime el número.\n{opciones}"


def quitar(descripcion):
    lista = pendientes_hoja()
    if descripcion not in lista:
        return "Ese recordatorio ya no está."
    respuesta = pedir_texto({"accion": "quitar", "numero": lista.index(descripcion) + 1})
    (CARPETA / "refrescar").touch()
    return respuesta


# ---------- charla con memoria ----------
def ollama(mensajes, formato=None):
    datos = {"model": MODELO, "stream": False, "think": False,
             "options": {"num_ctx": 2048}, "messages": mensajes}
    if formato:
        datos["format"] = formato
        datos["options"]["temperature"] = 0
    peticion = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(datos).encode(),
                                      {"Content-Type": "application/json"})
    with urllib.request.urlopen(peticion, timeout=600) as r:
        return json.load(r)["message"]["content"]


def charlar(mensaje, ahora):
    try:
        guardado = json.loads(CHARLA.read_text(encoding="utf-8"))
        vigente = ahora - datetime.fromisoformat(guardado["hora"]) <= MEMORIA
        anteriores = guardado["mensajes"] if vigente else []
    except (OSError, ValueError, KeyError):
        anteriores = []
    sistema = ("Responde en español, en menos de 100 palabras. "
               "Si no sabes algo, dilo. No inventes cifras ni ejemplos.")
    nuevo = {"role": "user", "content": mensaje[:600]}
    try:
        respuesta = ollama([{"role": "system", "content": sistema}] + anteriores + [nuevo])
    except Exception as error:
        print("Error del modelo:", error)
        return "La IA no ha contestado. Prueba otra vez en un momento."
    anteriores = (anteriores + [nuevo, {"role": "assistant", "content": respuesta[:600]}])[-6:]
    CHARLA.write_text(json.dumps({"hora": ahora.isoformat(), "mensajes": anteriores}, ensure_ascii=False),
                      encoding="utf-8")
    return respuesta


# ---------- preguntas de confirmación ----------
def proponer_movimiento(datos, ahora):
    guardar_pendiente(datos, ahora)
    if datos["importe"] is None:
        return "¿Cuánto has pagado?" if datos["tipo"] == "gasto" else "¿Cuánto has cobrado?"
    if datos["tipo"] == "gasto":
        texto = f"¿Apunto un gasto de {euros(datos['importe'])} en {datos['categoria']}"
    else:
        texto = f"¿Apunto un ingreso de {euros(datos['importe'])}"
    if datos["concepto"]:
        texto += f" ({datos['concepto']})"
    texto += "?"
    if datos.get("bizum"):
        texto += "\nMañana a las 12:00 te recuerdo que te deben el bizum."
    cola = ", no, u otra categoría." if datos["tipo"] == "gasto" else " o no."
    return texto + "\nResponde sí" + cola


def proponer_recordatorio(resto, original, ahora):
    try:
        fecha, hora, texto, _ = entender(resto, ahora)
    except ValueError as error:
        if str(error).startswith("¿"):
            guardar_pendiente({"tipo": "incompleto", "resto": resto, "original": original}, ahora)
            return "¿De qué me acuerdo y cuándo?" if not resto.strip(" ,.:") else str(error).split(" Ejemplo")[0]
        return str(error)
    guardar_pendiente({"tipo": "recordatorio", "fecha": fecha.isoformat(), "hora": hora,
                       "texto": texto, "original": original}, ahora)
    cuando = f"{DIAS[fecha.weekday()]} {fecha:%d/%m/%Y}" + (f" a las {hora}" if hora else " (sin hora)")
    return f"¿Guardo {cuando}, {texto}?\nResponde sí o no."


def ejecutar(datos, ahora):
    if datos["tipo"] == "recordatorio":
        fecha = date.fromisoformat(datos["fecha"])
        momento = None
        if datos["hora"]:
            momento = datetime.combine(fecha, datetime.strptime(datos["hora"], "%H:%M").time())
        return guardar(fecha, datos["hora"], datos["texto"], momento, ahora)
    importe = f"{datos['importe']:.2f}"
    if datos["tipo"] == "gasto":
        respuesta = apuntar(f"/gasto {importe} {datos['categoria']} {datos['concepto']}")
    else:
        respuesta = apuntar(f"/ingreso {importe} {datos['concepto'] or 'ingreso'}")
    if datos.get("bizum") and respuesta.startswith("Apuntado"):
        manana = ahora.date() + timedelta(days=1)
        concepto = datos["concepto"] or euros(datos["importe"])
        momento = datetime.combine(manana, datetime.min.time()).replace(hour=12)
        respuesta += "\n" + guardar(manana, "12:00", f"Te deben el bizum: {concepto}", momento, ahora)
    return respuesta


# Tu respuesta a una pregunta anterior. Devuelve None si hablas de otra cosa
def contestar(datos, mensaje, plano, ahora):
    palabra = plano.strip(" .!¡,")
    if datos["tipo"] == "incompleto":
        if palabra in ("no", "nada", "cancela"):
            return "Vale, no guardo nada."
        if RECORDAR.search(plano) or GASTO.search(plano) or INGRESO.search(plano):
            return None
        junto = (datos["resto"] + " " + mensaje).strip()
        try:
            entender(junto, ahora)
        except ValueError:
            return None
        return proponer_recordatorio(junto, datos["original"], ahora)

    if datos["tipo"] in ("quitar", "borrar_ultimo", "elegir"):
        if palabra in ("no", "cancela", "ninguno", "nada"):
            return "Vale, no borro nada."
        if datos["tipo"] == "elegir":
            if palabra.isdigit() and 1 <= int(palabra) <= len(datos["opciones"]):
                return quitar(datos["opciones"][int(palabra) - 1])
            return None
        if palabra in ("si", "vale", "ok", "borralo", "quitalo", "si, borralo", "si, quitalo"):
            if datos["tipo"] == "borrar_ultimo":
                return pedir_texto({"accion": "borrar"})
            return quitar(datos["descripcion"])
        return None

    movimiento = datos["tipo"] in ("gasto", "ingreso")
    if movimiento and datos["importe"] is None:
        importe, _ = buscar_importe(plano)
        if importe is None or len(plano.split()) > 4:
            return None
        datos["importe"] = importe
        return proponer_movimiento(datos, ahora)

    if palabra in ("si", "vale", "ok", "guardalo", "apuntalo", "si, apuntalo", "si, guardalo", "correcto"):
        return ejecutar(datos, ahora)

    if movimiento:
        # Correcciones: "no, es ocio" o "no, fueron 30"
        corta = len(plano.split()) <= 5
        nuevas = [c for c in CATEGORIAS if re.search(rf"\b{c}\b", plano)]
        importe, _ = buscar_importe(plano)
        cambio = datos["tipo"] == "gasto" and corta and nuevas
        if cambio:
            datos["categoria"] = nuevas[0]
        if corta and importe is not None:
            datos["importe"] = importe
            cambio = True
        if cambio:
            anotar_error(datos["original"], f"corregido: {mensaje}")
            return proponer_movimiento(datos, ahora)

    if palabra in ("no", "cancela", "no lo guardes", "mal"):
        anotar_error(datos["original"], f"dijo no a: {datos['tipo']}")
        return "Vale, no guardo nada."
    return None


# ---------- la IA, solo para lo que el código no reconoce ----------
INSTRUCCIONES = """Clasificas mensajes de un estudiante de España para su asistente. Responde solo con JSON.
intencion:
- recordatorio: quiere que le recuerdes o apuntes algo que tiene que hacer
- gasto: ha pagado o gastado dinero
- ingreso: ha recibido dinero
- dinero: pregunta cómo va de dinero
- agenda: pregunta qué tiene que hacer hoy
- charla: cualquier otra cosa
importe: euros del gasto o ingreso; si no hay, 0.
Ejemplos:
"que plan hay" -> agenda
"mi tía me ha soltado 50" -> ingreso, 50
"el martes toca renovar el abono" -> recordatorio
"he sacado un 8 en mates" -> charla"""
FORMATO = {"type": "object", "properties": {
    "intencion": {"type": "string", "enum": ["recordatorio", "gasto", "ingreso", "dinero", "agenda", "charla"]},
    "importe": {"type": "number"}}, "required": ["intencion", "importe"]}


def preguntar_modelo(mensaje):
    return json.loads(ollama([{"role": "system", "content": INSTRUCCIONES},
                              {"role": "user", "content": mensaje}], FORMATO))


def resumen(plano):
    return pedir_texto({"accion": "resumen", "periodo": "semana" if "semana" in plano else "mes"})


# Devuelve siempre la respuesta: la charla también se contesta aquí, con memoria
def frase(mensaje, ahora=None):
    ahora = ahora or datetime.now()
    mensaje = cifras(mensaje)  # "a las seis" -> "a las 6"
    plano = limpio(mensaje)

    pendiente_antes = None
    if PENDIENTE.exists():
        try:
            datos = json.loads(PENDIENTE.read_text(encoding="utf-8"))
            vigente = ahora - datetime.fromisoformat(datos["creado"]) <= CADUCA
        except (ValueError, KeyError):
            vigente = False
        PENDIENTE.unlink()
        if vigente and "tipo" in datos:
            respuesta = contestar(datos, mensaje, plano, ahora)
            if respuesta is not None:
                return respuesta
            pendiente_antes = datos

    for modulo in recientes([estudio, entreno]):
        respuesta = modulo.responder(plano, ahora)
        if respuesta is not None:
            return respuesta

    importe, hueco = buscar_importe(plano)
    gasto, ingreso = GASTO.search(plano), INGRESO.search(plano)
    bizum = BIZUM.search(plano)

    if OLVIDAR.search(plano):
        CHARLA.unlink(missing_ok=True)
        return "Hecho, he olvidado la charla."
    orden = QUITAR.search(plano)
    if orden:
        return pedir_quitar(orden[1], mensaje, ahora)

    # Preguntas: se contestan sin confirmar (y lo pendiente sigue esperando)
    consulta = None
    dia = DIA.search(plano)
    if ESTUDIO.search(plano):
        consulta = estudio.texto_plan(ahora)
    elif PREDICCION.search(plano):
        consulta = prediccion.informe()
    elif ENTRENO.search(plano):
        consulta = entreno.informe(ahora)
    elif HABITOS.search(plano):
        consulta = habitos.informe(ahora)
    elif dia:
        consulta = ver_dia(fecha_de(dia[1], ahora.date()))
    elif SEMANA.search(plano):
        consulta = proximos(ahora)
    elif LISTA.search(plano):
        consulta = pedir_texto({"accion": "listar"})
    elif AGENDA.search(plano):
        consulta = pedir_texto({"accion": "hoy"})
    elif DINERO.search(plano) and importe is None:
        consulta = resumen(plano)
    if consulta is not None:
        if pendiente_antes:
            guardar_pendiente(pendiente_antes, ahora)
            consulta += "\n\n(Aún tengo pendiente lo de antes: contéstame.)"
        return consulta

    # Dinero que entra o sale
    verbo = gasto or ingreso
    if verbo and (importe is not None or verbo[0] in PIDE_IMPORTE):
        tipo = "gasto" if gasto else "ingreso"
        huecos = [verbo.span()] + ([hueco] if hueco else []) + ([bizum.span()] if bizum else [])
        return proponer_movimiento(
            {"tipo": tipo, "importe": importe, "original": mensaje, "bizum": bool(bizum and gasto),
             "categoria": buscar_categoria(plano), "concepto": concepto_de(mensaje, plano, huecos)}, ahora)

    # Recordatorios
    aviso = RECORDAR.search(plano)
    if aviso:
        a, b = aviso.span()
        resto = (mensaje[:a] + " " + mensaje[b:]).strip(" ,.:;")
        resto = re.sub(r"^(?:oye|hola|jarvis)\b[ ,]*", "", resto, flags=re.I)
        return proponer_recordatorio(resto, mensaje, ahora)

    # Preguntas de saber: directas a la charla, sin clasificar
    if PREGUNTA.search(plano):
        return charlar(mensaje, ahora)

    # Lo demás: la IA
    try:
        salida = preguntar_modelo(mensaje)
        intencion = salida["intencion"]
    except Exception as error:
        print("Error del modelo:", error)
        return charlar(mensaje, ahora)
    if intencion == "dinero":
        return resumen(plano)
    # Si habla de un día futuro, no está preguntando por hoy
    futuro = re.search(r"(?<!la )\bmanana\b|\bel (?:lunes|martes|miercoles|jueves|viernes|sabado|domingo)\b", plano)
    if intencion == "agenda" and not futuro:
        return pedir_texto({"accion": "hoy"})
    if intencion in ("recordatorio", "agenda"):
        # Sin día ni hora no es un recordatorio: es charla (los claros ya van arriba)
        try:
            entender(mensaje, ahora)
        except ValueError as error:
            if str(error).startswith("¿Cuándo"):
                return charlar(mensaje, ahora)
        return proponer_recordatorio(mensaje, mensaje, ahora)
    # La cantidad la saca el código: así la IA no puede inventar cifras
    # Sin cantidad solo se pregunta si la frase habla de dinero
    habla_de_dinero = re.search(r"pag|gast|cobr|euro|pavo|pasta|dinero|bizum", plano)
    if intencion in ("gasto", "ingreso") and (importe is not None or habla_de_dinero):
        return proponer_movimiento(
            {"tipo": intencion, "importe": importe, "original": mensaje, "bizum": False,
             "categoria": buscar_categoria(plano),
             "concepto": concepto_de(mensaje, plano, [hueco] if hueco else [])}, ahora)
    return charlar(mensaje, ahora)
