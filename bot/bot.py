# El bot: recibe tus mensajes de Telegram y contesta. Solo te hace caso a ti
import json, time, urllib.request
from asistente import frase
from config import MI_ID, TOKEN
from gastos import apuntar

TELEGRAM = f"https://api.telegram.org/bot{TOKEN}/"
ORDENES = ("/gasto", "/ingreso", "/semana", "/mes", "/borrar", "/presupuesto",
           "/hoy", "/recordar", "/recordatorios", "/quitar")
AYUDA = """Háblame normal. Por ejemplo:
- me he gastado 12 en una pizza
- recuérdame mañana a las 9 llamar a casa
- qué me toca hoy
- cómo voy de dinero
- plan de estudio
- predicción
- cómo voy con el deporte
- mis hábitos"""


def pedir(metodo, datos, espera=30):
    peticion = urllib.request.Request(
        TELEGRAM + metodo, json.dumps(datos).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(peticion, timeout=espera) as r:
        return json.load(r)


def responder(texto):
    orden = texto.split()[0].lower()
    if orden in ("/start", "/ayuda"):
        return AYUDA
    if orden in ORDENES:
        return apuntar(texto)
    return frase(texto)


def atender(mensaje):
    texto = mensaje.get("text")
    if not texto or not texto.strip():
        return
    chat = mensaje["chat"]["id"]
    if chat != MI_ID:
        print("Ignorado un mensaje de otro usuario")
        return
    try:
        respuesta = responder(texto)
    except Exception as error:
        print("Error al contestar:", error)
        respuesta = "No he podido hacerlo. Revisa la conexión y prueba otra vez."
    pedir("sendMessage", {"chat_id": chat, "text": respuesta[:4000]})


def main():
    siguiente = 0
    print("Bot en marcha. Ctrl+C para pararlo.")
    while True:
        try:
            novedades = pedir("getUpdates", {"offset": siguiente, "timeout": 50}, 60)
            for novedad in novedades["result"]:
                siguiente = novedad["update_id"] + 1
                atender(novedad.get("message", {}))
        except Exception as error:
            print("Error:", error)
            time.sleep(5)


if __name__ == "__main__":
    main()
