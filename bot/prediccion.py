# Predicción de fin de mes: con lo que has gastado, cuánto te quedará
# Las cuentas las hace este código; la IA no interviene
import calendar, json
from datetime import date, timedelta
from gastos import pedir_texto

# ---------- tus reglas (puedes cambiarlas) ----------
DIAS_MEDIA = 30   # con cuántos días atrás calcula tu gasto diario
DIAS_MINIMOS = 7  # con menos días de datos, avisa de que es poco fiable


def euros(n):
    return f"{n:.2f} €".replace(".", ",")


# Devuelve (datos, None) o (None, mensaje de error)
def leer():
    respuesta = pedir_texto({"accion": "prediccion"})
    if respuesta == "Orden desconocida":
        return None, "La hoja está sin actualizar. Publica la versión nueva del Apps Script."
    try:
        return json.loads(respuesta), None
    except ValueError:
        return None, respuesta


# Quita de cada mes los movimientos que son un gasto o ingreso fijo (mismo tipo y cantidad)
# Devuelve (movimientos variables, fijos que faltan por apuntar este mes)
def separar(movimientos, fijos, hoy):
    variables, sin_usar = [], {}
    for m in movimientos:
        mes = m["fecha"][:7]
        libres = sin_usar.setdefault(mes, list(fijos))
        igual = next((f for f in libres if f["tipo"] == m["tipo"] and abs(f["importe"] - m["importe"]) < 0.005), None)
        if igual:
            libres.remove(igual)
        else:
            variables.append(m)
    return variables, sin_usar.get(hoy.isoformat()[:7], list(fijos))


def calcular(datos):
    hoy = date.fromisoformat(datos["hoy"])
    movimientos, fijos = datos["movimientos"], datos["fijos"]
    mes = hoy.isoformat()[:7]
    restantes = calendar.monthrange(hoy.year, hoy.month)[1] - hoy.day
    variables, pendientes = separar(movimientos, fijos, hoy)

    def suma(lista, tipo):
        return sum(m["importe"] for m in lista if m["tipo"] == tipo)

    # Días de datos: desde tu primer apunte, sin pasar de DIAS_MEDIA
    primera = date.fromisoformat(datos["primera"]) if datos["primera"] else hoy
    dias = min(DIAS_MEDIA, (hoy - primera).days + 1)
    desde = (hoy - timedelta(days=dias - 1)).isoformat()
    recientes = [m for m in variables if m["tipo"] == "Gasto" and m["fecha"] >= desde]
    media = sum(m["importe"] for m in recientes) / dias

    del_mes = [m for m in movimientos if m["fecha"][:7] == mes]
    ingresos = suma(del_mes, "Ingreso") + suma(pendientes, "Ingreso")
    gastado = suma(del_mes, "Gasto")
    fijos_pendientes = suma(pendientes, "Gasto")
    previsto = gastado + fijos_pendientes + media * restantes

    # Categorías que, a este ritmo, superan su presupuesto
    pasadas = []
    for categoria, limite in datos["limites"].items():
        ya = sum(m["importe"] for m in del_mes if m["tipo"] == "Gasto" and m["categoria"] == categoria)
        ritmo = sum(m["importe"] for m in recientes if m["categoria"] == categoria) / dias
        total = ya + ritmo * restantes
        if total > limite + 0.005:
            pasadas.append((categoria, total, limite))

    # Si no llega, el día aproximado en que se acaba el dinero
    saldo = ingresos - previsto
    se_acaba = None
    if ingresos and saldo < 0:
        margen = ingresos - gastado - fijos_pendientes
        se_acaba = hoy.day + int(margen // media) if margen > 0 and media else hoy.day
    return {"restantes": restantes, "dias": dias, "media": media, "ingresos": ingresos, "gastado": gastado,
            "fijos_pendientes": fijos_pendientes, "previsto": previsto, "saldo": saldo,
            "se_acaba": se_acaba, "pasadas": pasadas}


def texto(datos):
    if not datos["primera"]:
        return "Aún no tengo apuntes para calcular nada."
    r = calcular(datos)
    lineas = ["Predicción de fin de mes",
              f"Gastado este mes: {euros(r['gastado'])}",
              f"Fijos por pagar: {euros(r['fijos_pendientes'])}",
              f"Gasto diario medio: {euros(r['media'])} (quedan {r['restantes']} días)",
              f"Gasto total previsto: {euros(r['previsto'])}"]
    if not r["ingresos"]:
        lineas.append("No hay ingresos este mes, así que no puedo decirte si llegas.")
    elif r["saldo"] >= 0:
        lineas.append(f"Ingresos del mes: {euros(r['ingresos'])}")
        lineas.append(f"Llegas. Te sobrarán unos {euros(r['saldo'])}.")
    else:
        lineas.append(f"Ingresos del mes: {euros(r['ingresos'])}")
        lineas.append(f"No llegas: te faltarán unos {euros(-r['saldo'])}. "
                      f"A este ritmo, el dinero se acaba hacia el día {r['se_acaba']}.")
    for categoria, total, limite in r["pasadas"]:
        lineas.append(f"Ojo: en {categoria} vas camino de {euros(total)}, con un límite de {euros(limite)}.")
    if r["dias"] < DIAS_MINIMOS:
        lineas.append(f"Poco fiable: solo hay {r['dias']} día(s) de datos.")
    if datos.get("malas"):
        lineas.append("No entiendo las filas " + ", ".join(map(str, datos["malas"])) + " de Fijos.")
    return "\n".join(lineas)


def informe():
    datos, error = leer()
    return error or texto(datos)


# Lo que se añade al parte de los lunes
def para_parte():
    datos, error = leer()
    return "" if error else "\n\n" + texto(datos)
