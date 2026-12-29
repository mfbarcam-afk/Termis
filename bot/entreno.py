# Entrenador: pregunta cómo fue el deporte y sube la dificultad poco a poco
# Las cuentas las hace este código; la IA no interviene
import json
from datetime import date, timedelta
from gastos import CARPETA, pedir_texto

# ---------- tus reglas (puedes cambiarlas) ----------
FACILES_PARA_SUBIR = 2  # veces seguidas "fácil" para subir un nivel
NIVEL_MAXIMO = 5        # tope, para no pasarse
# Qué añade cada nivel, según el nombre de la rutina: (palabra, cantidad, texto)
SUBIDAS = [("fuerza", 1, "repetición(es) en cada ejercicio"),
           ("intervalos", 1, "serie(s) de 200 m"),
           ("carrera", 3, "minutos"),
           ("rodaje", 5, "minutos")]

PREGUNTA = CARPETA / "entreno_pregunta.json"  # lo que espera tu respuesta
RESPUESTAS = {"facil": "fácil", "muy facil": "fácil", "bien": "bien", "normal": "bien",
              "dificil": "difícil", "duro": "difícil", "muy duro": "difícil",
              "dolor": "dolor", "me duele": "dolor", "con dolor": "dolor", "me ha dolido": "dolor",
              "no": "no", "no lo he hecho": "no", "no he entrenado": "no"}


# Devuelve (datos, None) o (None, mensaje de error)
def leer():
    respuesta = pedir_texto({"accion": "entreno"})
    if respuesta == "Orden desconocida":
        return None, "La hoja está sin actualizar. Publica la versión nueva del Apps Script."
    try:
        return json.loads(respuesta), None
    except ValueError:
        return None, respuesta


# Recorre tu historial de una rutina y devuelve (nivel, veces hechas, último resultado)
def estado(historial, rutina):
    nivel = seguidas = hechas = 0
    ultimo = ""
    for h in sorted(historial, key=lambda x: x["fecha"]):
        if h["rutina"] != rutina or h["resultado"] == "no":
            continue
        hechas += 1
        ultimo = h["resultado"]
        seguidas = seguidas + 1 if ultimo == "fácil" else 0
        if seguidas >= FACILES_PARA_SUBIR:
            nivel = min(nivel + 1, NIVEL_MAXIMO)
            seguidas = 0
    return nivel, hechas, ultimo


def subida(rutina, nivel):
    for palabra, cantidad, texto in SUBIDAS:
        if palabra in rutina.lower():
            return f"+{cantidad * nivel} {texto}"
    return "un poco más que al principio"


# Lo que se añade al parte de la mañana
def para_parte():
    datos, error = leer()
    if error or not datos["rutina"]:
        return ""
    nivel, _, ultimo = estado(datos["historial"], datos["rutina"])
    lineas = []
    if nivel:
        lineas.append(f"{datos['rutina']}, nivel {nivel}: {subida(datos['rutina'], nivel)}.")
    if ultimo == "dolor":
        lineas.append("La última vez hubo dolor: hoy no fuerces y para si vuelve.")
    return "\n\nEntrenador\n" + "\n".join(lineas) if lineas else ""


# La pregunta de después del deporte. Devuelve (hecho, mensaje):
# hecho=False significa que aún no es la hora y hay que volver a mirar luego
def preguntar(ahora):
    datos, error = leer()
    if error:
        raise ValueError(error)
    hoy = ahora.date().isoformat()
    rutina, fin = datos["rutina"], datos["fin"]
    if not rutina or not fin or "descanso" in rutina.lower():
        return True, None
    if any(h["fecha"] == hoy for h in datos["historial"]):
        return True, None
    if f"{ahora:%H:%M}" < fin:
        return False, None
    PREGUNTA.write_text(json.dumps({"fecha": hoy, "rutina": rutina}, ensure_ascii=False), encoding="utf-8")
    return True, f"¿Qué tal {rutina}?\nResponde: fácil, bien, difícil, dolor o no (si no lo has hecho)."


# Tu respuesta. Devuelve None si hablas de otra cosa
def responder(plano, ahora):
    resultado = RESPUESTAS.get(plano.strip(" .!¡"))
    if not resultado:
        return None
    try:
        guardada = json.loads(PREGUNTA.read_text(encoding="utf-8"))
        dia = date.fromisoformat(guardada["fecha"])
        rutina = guardada["rutina"]
    except (OSError, ValueError, KeyError):
        return None
    if ahora.date() - dia > timedelta(days=1):
        return None
    datos, error = leer()
    if error:
        return "No se ha podido apuntar. Contéstame otra vez en un momento."
    antes = estado(datos["historial"], rutina)[0]
    if pedir_texto({"accion": "entreno_apuntar", "fecha": dia.isoformat(),
                    "rutina": rutina, "resultado": resultado}) != "OK":
        return "No se ha podido apuntar. Contéstame otra vez en un momento."
    PREGUNTA.unlink()
    despues = estado(datos["historial"] + [{"fecha": dia.isoformat(), "rutina": rutina,
                                            "resultado": resultado}], rutina)[0]
    if resultado == "no":
        return "Apuntado: hoy no. El próximo día, otra vez."
    if resultado == "dolor":
        return "Apuntado. No voy a subir nada. Si el dolor sigue, consulta a un fisio o a un médico."
    if despues > antes:
        return f"Apuntado. Subes a nivel {despues} en {rutina}: {subida(rutina, despues)}."
    return "Apuntado."


def texto_progreso(datos, hoy):
    hace_7 = (hoy - timedelta(days=6)).isoformat()
    semana = [h for h in datos["historial"] if h["fecha"] >= hace_7 and h["resultado"] != "no"]
    lineas = ["Deporte", f"Sesiones hechas en los últimos 7 días: {len(semana)}."]
    for rutina in sorted({h["rutina"] for h in datos["historial"]}):
        nivel, hechas, _ = estado(datos["historial"], rutina)
        if hechas:
            lineas.append(f"{rutina}: {hechas} en total, nivel {nivel}.")
    return "\n".join(lineas)


def informe(ahora):
    datos, error = leer()
    return error or texto_progreso(datos, ahora.date())
