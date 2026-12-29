# Avisador: manda el parte de la mañana y los avisos de los recordatorios
import json, time, urllib.request
from datetime import datetime, timedelta
from config import MI_ID, TOKEN
from gastos import CARPETA, enviar
from asistente import resumen_domingo
import entreno, estudio, habitos, prediccion

ENVIADOS = CARPETA / "enviados.json"
REFRESCAR = CARPETA / "refrescar"  # lo crea el bot al cambiar un recordatorio

HORA_PARTE_LABORABLE = "06:00"
HORA_PARTE_FINDE = "08:00"
ANTELACIONES = (60, 15, 0)  # minutos antes de cada recordatorio (0 = a la hora)
CADA_CUANTO = 900        # segundos entre consultas a la hoja


def telegram(texto):
    datos = json.dumps({"chat_id": MI_ID, "text": texto[:4000]}).encode()
    peticion = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage", datos,
        {"Content-Type": "application/json"})
    with urllib.request.urlopen(peticion, timeout=30) as r:
        r.read()


def leer_enviados():
    try:
        return set(json.loads(ENVIADOS.read_text()))
    except (OSError, ValueError):
        return set()


def guardar_enviados(enviados, ahora):
    # Solo se guardan los de ayer en adelante, para que el archivo no crezca
    ayer = (ahora - timedelta(days=1)).strftime("%Y-%m-%d")
    ENVIADOS.write_text(json.dumps(sorted(c for c in enviados if c[:10] >= ayer)))


# Devuelve los mensajes que tocan ahora, cada uno con las marcas que hay que apuntar
def pendientes(datos, ahora, enviados):
    mensajes = []
    hoy = ahora.strftime("%Y-%m-%d")

    hora_parte = HORA_PARTE_FINDE if ahora.weekday() >= 5 else HORA_PARTE_LABORABLE
    momento = datetime.strptime(f"{hoy} {hora_parte}", "%Y-%m-%d %H:%M")
    marca = f"{hoy} parte"
    if datos["fecha"] == hoy and ahora >= momento and marca not in enviados:
        atrasado = "(atrasado)\n" if ahora - momento > timedelta(minutes=10) else ""
        mensajes.append((atrasado + datos["parte"], [marca]))

    for r in datos["recordatorios"]:
        evento = datetime.strptime(f"{r['fecha']} {r['hora']}", "%Y-%m-%d %H:%M")
        base = f"{r['fecha']} {r['hora']} {r['texto']}"
        marcas = {m: f"{base} {m}" for m in ANTELACIONES}
        if ahora >= evento:
            # Es la hora (con hasta 10 minutos de margen si el móvil se retrasa)
            if ahora - evento <= timedelta(minutes=10):
                if marcas[0] not in enviados:
                    mensajes.append((f"Es la hora: {r['hora']} {r['texto']}", list(marcas.values())))
            # Pasó hace más: solo se avisa si es de hoy y no llegó ningún aviso
            elif r["fecha"] == hoy and not any(c in enviados for c in marcas.values()):
                mensajes.append((f"Se te pasó: {r['hora']} {r['texto']}", list(marcas.values())))
            continue
        tocan = [m for m in ANTELACIONES if ahora >= evento - timedelta(minutes=m)]
        if tocan and marcas[min(tocan)] not in enviados:
            faltan = max(1, round((evento - ahora).total_seconds() / 60))
            mensajes.append((f"Recordatorio en {faltan} min: {r['hora']} {r['texto']}",
                             [marcas[m] for m in tocan]))
    return mensajes


def main():
    datos = None
    proxima_consulta = 0
    reintento_estudio = 0
    reintento_entreno = 0
    reintento_domingo = 0
    print("Avisador en marcha.")
    while True:
        try:
            ahora = datetime.now()
            if REFRESCAR.exists():
                REFRESCAR.unlink()
                proxima_consulta = 0
            if time.time() >= proxima_consulta or (datos and datos["fecha"] != ahora.strftime("%Y-%m-%d")):
                proxima_consulta = time.time() + 60  # si falla la red, reintenta en 1 minuto
                respuesta = enviar({"accion": "avisos"})
                try:
                    datos = json.loads(respuesta)
                except ValueError:
                    proxima_consulta = time.time() + CADA_CUANTO
                    raise ValueError("La hoja no ha devuelto la agenda. Revisa el Apps Script y la clave.")
                proxima_consulta = time.time() + CADA_CUANTO
        except Exception as error:
            print("Error al consultar:", error)
        try:
            if datos:
                ahora = datetime.now()
                enviados = leer_enviados()
                for texto, marcas in pendientes(datos, ahora, enviados):
                    if marcas[0].endswith(" parte"):
                        try:
                            texto += estudio.para_parte(ahora)
                        except Exception as error:
                            print("Error en el plan de estudio:", error)
                        try:
                            if ahora.weekday() == 0:  # los lunes, la predicción
                                texto += prediccion.para_parte()
                        except Exception as error:
                            print("Error en la predicción:", error)
                        try:
                            texto += entreno.para_parte()
                        except Exception as error:
                            print("Error en el entrenador:", error)
                    telegram(texto)
                    enviados.update(marcas)
                    guardar_enviados(enviados, ahora)
                    print("Enviado:", marcas[0])
                # Domingo a partir de las 19:00: resumen de la semana, una sola vez
                marca = f"{ahora:%Y-%m-%d} domingo"
                enviados = leer_enviados()
                if ahora.weekday() == 6 and ahora.hour >= 19 and marca not in enviados and time.time() >= reintento_domingo:
                    reintento_domingo = time.time() + 600  # si falla, reintenta en 10 minutos
                    try:
                        resumen = resumen_domingo(ahora)
                        for parte, funcion in (("el entrenador", entreno.informe), ("los hábitos", habitos.para_domingo)):
                            try:
                                resumen += "\n\n" + funcion(ahora).strip()
                            except Exception as error:
                                print(f"Error en {parte}:", error)
                        telegram(resumen.strip())
                        enviados.add(marca)
                        guardar_enviados(enviados, ahora)
                    except Exception as error:
                        print("Error en el resumen del domingo:", error)
                # Después del deporte pregunta cómo ha ido, una sola vez
                marca = f"{ahora:%Y-%m-%d} entreno"
                enviados = leer_enviados()
                if marca not in enviados and time.time() >= reintento_entreno:
                    reintento_entreno = time.time() + 600  # vuelve a mirar en 10 minutos
                    try:
                        hecho, pregunta = entreno.preguntar(ahora)
                        if pregunta:
                            telegram(pregunta)
                        if hecho:
                            enviados.add(marca)
                            guardar_enviados(enviados, ahora)
                    except Exception as error:
                        print("Error en el entrenador:", error)
                # Cada noche pregunta por las sesiones de estudio, una sola vez
                marca = f"{ahora:%Y-%m-%d} estudio"
                enviados = leer_enviados()
                if ahora.hour >= estudio.HORA_PREGUNTA and marca not in enviados and time.time() >= reintento_estudio:
                    reintento_estudio = time.time() + 600  # si falla, reintenta en 10 minutos
                    pregunta = estudio.preguntar(ahora)
                    if pregunta:
                        telegram(pregunta)
                    enviados.add(marca)
                    guardar_enviados(enviados, ahora)
        except Exception as error:
            print("Error al avisar:", error)
        time.sleep(10)


if __name__ == "__main__":
    main()
