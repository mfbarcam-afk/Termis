# Detective de hábitos: compara tu gasto, tu estudio y tu deporte día a día
# Solo cuenta medias; que dos cosas coincidan no significa que una cause la otra
from datetime import date, timedelta
import entreno, estudio, prediccion

# ---------- tus reglas (puedes cambiarlas) ----------
DIAS_MINIMOS = 28       # sin estas semanas de datos no saca conclusiones
MINIMO_GRUPO = 8        # días como mínimo en cada lado de una comparación
DIFERENCIA_CLARA = 0.2  # 0.2 = por debajo de un 20 % no se considera diferencia
DIAS_MIRADOS = 60       # cuánto tiempo atrás mira


# Devuelve ((dinero, deporte, estudio), None) o (None, mensaje de error)
def leer():
    todo = []
    for modulo in (prediccion, entreno, estudio):
        datos, error = modulo.leer()
        if error:
            return None, error
        todo.append(datos)
    return tuple(todo), None


def media(valores):
    return sum(valores) / len(valores)


# Compara dos grupos de días. Devuelve una línea de texto, o None si faltan días
def comparar(titulo, con, sin, formato):
    if len(con[1]) < MINIMO_GRUPO or len(sin[1]) < MINIMO_GRUPO:
        return None
    a, b = media(con[1]), media(sin[1])
    mayor = max(a, b)
    linea = (f"{titulo}\n  {con[0]} ({len(con[1])} días): {formato(a)}\n"
             f"  {sin[0]} ({len(sin[1])} días): {formato(b)}")
    if not mayor or abs(a - b) / mayor < DIFERENCIA_CLARA:
        linea += "\n  Sin diferencia clara."
    return linea


# Devuelve (días de datos, lista de comparaciones)
def calcular(dinero, deporte, estudios, hoy):
    entrenado = {h["fecha"]: h["resultado"] != "no" for h in deporte["historial"]}
    sesiones = {}
    for h in estudios["hechas"]:
        sesiones.setdefault(h["fecha"], []).append(h["hecho"])
    apuntados = list(entrenado) + list(sesiones)
    if not apuntados or not dinero["primera"]:
        return 0, []

    # Desde que hay datos de dinero y de hábitos, hasta ayer (hoy aún no ha terminado)
    desde = max(date.fromisoformat(max(min(apuntados), dinero["primera"])), hoy - timedelta(days=DIAS_MIRADOS))
    dias = [(desde + timedelta(days=i)).isoformat() for i in range((hoy - desde).days)]

    # Los gastos fijos no cuentan: no dependen de lo que hagas ese día
    variables, _ = prediccion.separar(dinero["movimientos"], dinero["fijos"], hoy)
    gasto = dict.fromkeys(dias, 0.0)
    for m in variables:
        if m["tipo"] == "Gasto" and m["fecha"] in gasto:
            gasto[m["fecha"]] += m["importe"]

    estudiado = {d: any(v) for d, v in sesiones.items()}

    def repartir(valores, marcas, lado):
        return [valores[d] for d in dias if d in valores and marcas.get(d) is lado]

    cumplido = {d: 100 * sum(v) / len(v) for d, v in sesiones.items()}
    lineas = [
        comparar("Gasto al día y deporte", ("Entrenas", repartir(gasto, entrenado, True)),
                 ("No entrenas", repartir(gasto, entrenado, False)), prediccion.euros),
        comparar("Gasto al día y estudio", ("Estudias", repartir(gasto, estudiado, True)),
                 ("No estudias", repartir(gasto, estudiado, False)), prediccion.euros),
        comparar("Estudio cumplido y deporte", ("Entrenas", repartir(cumplido, entrenado, True)),
                 ("No entrenas", repartir(cumplido, entrenado, False)), lambda x: f"{x:.0f} % de las sesiones")]
    return len(dias), [x for x in lineas if x]


def texto(dias, lineas):
    if dias < DIAS_MINIMOS:
        return f"Detective de hábitos: llevo {dias} días de datos y necesito {DIAS_MINIMOS}."
    if not lineas:
        return (f"Detective de hábitos: aún no puedo comparar. Necesito al menos {MINIMO_GRUPO} días "
                "de cada tipo (por ejemplo, entrenando y sin entrenar).")
    return "\n\n".join(["Detective de hábitos"] + lineas
                       + ["Son coincidencias, no causas. Los días sin apuntes cuentan como 0 € gastados."])


def informe(ahora):
    datos, error = leer()
    return error or texto(*calcular(*datos, ahora.date()))


# Para el resumen del domingo: solo aparece cuando ya hay algo que contar
def para_domingo(ahora):
    datos, error = leer()
    if error:
        return ""
    dias, lineas = calcular(*datos, ahora.date())
    return "\n\n" + texto(dias, lineas) if dias >= DIAS_MINIMOS and lineas else ""
