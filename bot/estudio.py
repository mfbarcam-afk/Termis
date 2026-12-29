# Plan de estudio: reparte los temas de cada examen en tus huecos de "Estudio"
# Las cuentas las hace este código; la IA no interviene
import json, re
from datetime import date, timedelta
from gastos import CARPETA, DIAS, pedir_texto

# ---------- tus reglas (puedes cambiarlas) ----------
MINUTOS_SESION = 50    # cuánto dura una sesión de estudio
MINUTOS_DESCANSO = 10  # descanso entre sesiones del mismo hueco
DIAS_REPASO = 2        # días antes del examen reservados para repasar
REPASOS = 2            # sesiones de repaso por asignatura
HORA_PREGUNTA = 21     # hora a la que te pregunta si has estudiado

PREGUNTA = CARPETA / "estudio_pregunta.json"  # lo que espera tu "sí" o "no"


# Devuelve (datos, None) o (None, mensaje de error)
def leer():
    respuesta = pedir_texto({"accion": "estudio"})
    if respuesta == "Orden desconocida":
        return None, "La hoja está sin actualizar. Publica la versión nueva del Apps Script."
    try:
        return json.loads(respuesta), None
    except ValueError:
        return None, respuesta


# Las sesiones que necesita un examen: cada tema tantas veces como su dificultad
def tareas(examen):
    temas = examen["temas"].strip()
    if temas.isdigit():
        temas = [f"Tema {i}" for i in range(1, int(temas) + 1)]
    else:
        temas = [t.strip() for t in temas.split(",") if t.strip()]
    veces = examen["dificultad"]
    return [t if veces == 1 else f"{t} ({i}/{veces})" for t in temas for i in range(1, veces + 1)]


# Las sesiones que caben en un día, sacadas de los huecos "Estudio" de tu horario
def sesiones_del_dia(huecos, dia):
    sesiones = []
    for inicio, fin in huecos.get(DIAS[dia.weekday()], []):
        h, m = map(int, inicio.split(":"))
        actual = h * 60 + m
        h, m = map(int, fin.split(":"))
        final = h * 60 + m
        while actual + MINUTOS_SESION <= final:
            sesiones.append(f"{actual // 60:02d}:{actual % 60:02d}")
            actual += MINUTOS_SESION + MINUTOS_DESCANSO
    return sesiones


# Devuelve (plan, avisos). El plan es una lista de sesiones ordenadas por fecha
def calcular(datos, hoy):
    contestados = {h["fecha"] for h in datos["hechas"]}
    examenes = []
    for e in datos["examenes"]:
        fecha = date.fromisoformat(e["fecha"])
        if fecha <= hoy:
            continue
        nombre = e["asignatura"]
        # Lo estudiado para un examen anterior de la misma asignatura no cuenta para este
        anterior = max((o["fecha"] for o in datos["examenes"]
                        if o["asignatura"] == nombre and o["fecha"] < e["fecha"]), default="")
        hechas = {(h["asignatura"], h["tarea"]) for h in datos["hechas"] if h["hecho"] and h["fecha"] > anterior}
        examenes.append({
            "nombre": nombre, "fecha": fecha, "repaso_desde": fecha - timedelta(days=DIAS_REPASO),
            "temas": [t for t in tareas(e) if (nombre, t) not in hechas],
            "repasos": [r for r in (f"Repaso {i}" for i in range(1, REPASOS + 1)) if (nombre, r) not in hechas]})
    examenes.sort(key=lambda e: e["fecha"])
    if not examenes:
        return [], []

    # Todos los huecos libres desde hoy hasta el último examen
    libres = []
    dia = hoy
    while dia < examenes[-1]["fecha"]:
        if not (dia == hoy and hoy.isoformat() in contestados):
            libres += [(dia, hora) for hora in sesiones_del_dia(datos["huecos"], dia)]
        dia += timedelta(days=1)

    plan, apurados = [], set()
    for i, (dia, hora) in enumerate(libres):
        abiertos = [e for e in examenes if dia < e["fecha"]]
        # En los días de repaso de un examen, ese examen manda: primero lo que falte, luego repaso
        elegido = next((e for e in abiertos if dia >= e["repaso_desde"] and (e["temas"] or e["repasos"])), None)
        if not elegido:
            elegido = elegir([e for e in abiertos if e["temas"] and dia < e["repaso_desde"]], libres[i:])
        if not elegido:
            continue
        if elegido["temas"]:
            tarea = elegido["temas"].pop(0)
            if dia >= elegido["repaso_desde"]:
                apurados.add(elegido["nombre"])
        else:
            tarea = elegido["repasos"].pop(0)
        plan.append({"fecha": dia, "hora": hora, "asignatura": elegido["nombre"], "tarea": tarea})

    avisos = []
    for e in examenes:
        faltan = len(e["temas"])
        if faltan:
            cuantas = "1 sesión" if faltan == 1 else f"{faltan} sesiones"
            avisos.append(f"Ojo: en {e['nombre']} no te cabe todo antes del examen: sobran {cuantas}.")
        elif e["nombre"] in apurados:
            avisos.append(f"Ojo: vas justo en {e['nombre']}, hay temas en los días de repaso.")
    return plan, avisos


# Qué asignatura toca en el hueco actual
def elegir(candidatos, libres):
    if not candidatos:
        return None
    hoy = libres[0][0]

    def huecos_hasta(e):
        return sum(1 for d, _ in libres if hoy <= d < e["repaso_desde"])

    # 1) Si algún plazo ya no da margen, manda el examen más cercano (vienen ordenados por fecha)
    for e in candidatos:
        pendiente = sum(len(o["temas"]) for o in candidatos if o["repaso_desde"] <= e["repaso_desde"])
        if pendiente >= huecos_hasta(e):
            return candidatos[0]
    # 2) Si hay margen, se alternan: gana la que más sesiones tiene para los huecos que le quedan
    return max(candidatos, key=lambda e: len(e["temas"]) / max(huecos_hasta(e), 1))


def linea(s):
    return f"{s['hora']} {s['asignatura']}: {s['tarea']}"


def texto_plan(ahora):
    datos, error = leer()
    if error:
        return error
    extra = []
    if datos.get("malas"):
        filas = ", ".join(str(f) for f in datos["malas"])
        extra.append(f"No entiendo las filas {filas} de Exámenes. Revisa fecha, temas y dificultad.")
    plan, avisos = calcular(datos, ahora.date())
    if not plan:
        return "\n".join(extra or ["No hay sesiones. Apunta tus exámenes en la pestaña Exámenes de la hoja."])
    lineas = ["Plan de estudio (próximos 7 días)"]
    dia = None
    for s in plan:
        if s["fecha"] >= ahora.date() + timedelta(days=7):
            break
        if s["fecha"] != dia:
            dia = s["fecha"]
            lineas += ["", f"{DIAS[dia.weekday()].capitalize()} {dia:%d/%m}"]
        lineas.append(linea(s))
    if avisos or extra:
        lineas += [""] + avisos + extra
    return "\n".join(lineas)


def de_hoy(datos, ahora):
    return [s for s in calcular(datos, ahora.date())[0] if s["fecha"] == ahora.date()]


# Lo que se añade al parte de la mañana
def para_parte(ahora):
    datos, error = leer()
    if error:
        return ""
    sesiones = de_hoy(datos, ahora)
    return "\n\nPlan de estudio\n" + "\n".join(linea(s) for s in sesiones) if sesiones else ""


# La pregunta de la noche (o None si hoy no tocaba estudiar)
def preguntar(ahora):
    datos, error = leer()
    if error:
        raise ValueError(error)
    sesiones = de_hoy(datos, ahora)
    if not sesiones:
        return None
    lista = [{"asignatura": s["asignatura"], "tarea": s["tarea"]} for s in sesiones]
    PREGUNTA.write_text(json.dumps({"fecha": ahora.date().isoformat(), "sesiones": lista},
                                   ensure_ascii=False), encoding="utf-8")
    opciones = "\n".join(f"{i}. {s['asignatura']}: {s['tarea']}" for i, s in enumerate(lista, 1))
    return (f"¿Has estudiado hoy?\n{opciones}\n\n"
            "Responde sí (todo), no (nada) o los números que hiciste, por ejemplo: 1")


# Tu respuesta a la pregunta de la noche. Devuelve None si hablas de otra cosa
def responder(plano, ahora):
    try:
        guardada = json.loads(PREGUNTA.read_text(encoding="utf-8"))
        dia = date.fromisoformat(guardada["fecha"])
        sesiones = guardada["sesiones"]
    except (OSError, ValueError, KeyError):
        return None
    if ahora.date() - dia > timedelta(days=1):
        return None
    palabra = plano.strip(" .!¡")
    total = len(sesiones)
    if palabra in ("si", "todo", "si, todo"):
        hechos = set(range(1, total + 1))
    elif palabra in ("no", "nada"):
        hechos = set()
    elif re.fullmatch(r"\d{1,2}(?:(?:\s*(?:,|y)\s*|\s+)\d{1,2})*", palabra):
        hechos = {int(n) for n in re.findall(r"\d+", palabra)}
        if not hechos <= set(range(1, total + 1)):
            return f"Solo hay {total}. Responde sí, no o los números que hiciste."
    else:
        return None
    filas = [dict(s, hecho=i in hechos) for i, s in enumerate(sesiones, 1)]
    respuesta = pedir_texto({"accion": "estudio_hecho", "fecha": dia.isoformat(), "filas": filas})
    if respuesta != "OK":
        return "No se ha podido apuntar. Contéstame otra vez en un momento."
    PREGUNTA.unlink()
    faltan = total - len(hechos)
    if not faltan:
        return f"Apuntado: {total} de {total}. Buen trabajo."
    return f"Apuntado: {len(hechos)} de {total}. Lo que falta lo recoloco en los próximos huecos."
