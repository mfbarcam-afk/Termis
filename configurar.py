# Pregunta tus datos, los comprueba y los guarda solo en este móvil
import getpass, json, os, urllib.request
from pathlib import Path

DATOS = Path(os.environ.get("JARVIS_DATOS", Path(__file__).resolve().parent / "datos"))
MODELO_RECOMENDADO = "qwen3.5:2b-q4_K_M"


def pedir(url, datos, espera=60):
    peticion = urllib.request.Request(url, json.dumps(datos).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(peticion, timeout=espera) as r:
        return r.read().decode()


def pedir_token():
    while True:
        token = getpass.getpass("1. Pega el token de @BotFather (no se ve al pegarlo) y pulsa Enter: ").strip()
        try:
            bot = json.loads(pedir(f"https://api.telegram.org/bot{token}/getMe", {}))["result"]
            print(f"   Bot encontrado: @{bot['username']}")
            return token
        except Exception:
            print("   Ese token no funciona. Cópialo entero y prueba otra vez.")


def pedir_id(token):
    while True:
        input("2. Escribe 'hola' a tu bot en Telegram y después pulsa Enter aquí: ")
        try:
            respuesta = json.loads(pedir(f"https://api.telegram.org/bot{token}/getUpdates", {}))
            mensajes = [n["message"] for n in respuesta["result"] if "message" in n]
        except Exception as error:
            print("   No he podido mirar (si el bot ya está en marcha, páralo).", error)
            continue
        if not mensajes:
            print("   No veo ningún mensaje todavía.")
            continue
        autor = mensajes[-1]["from"]
        if input(f"   El último es de {autor.get('first_name', '?')}. ¿Eres tú? (s/n): ").strip().lower() == "s":
            return autor["id"]


def pedir_hoja():
    while True:
        url = input("3. Pega la dirección de tu Apps Script (acaba en /exec): ").strip()
        clave = getpass.getpass("4. Pega la clave que te dio la función preparar (no se ve): ").strip()
        try:
            respuesta = pedir(url, {"accion": "ultimo", "clave": clave})
        except Exception as error:
            print("   No he podido conectar:", error)
            continue
        if respuesta.startswith(("No hay", "Último")):
            print("   La hoja contesta.")
            return url, clave
        if respuesta == "Clave incorrecta":
            print("   La clave no coincide.")
        else:
            print("   La hoja no contesta como debe. Revisa que el acceso sea 'Cualquier usuario'.")


def main():
    archivo = DATOS / "config.json"
    if archivo.exists() and input("Ya hay una configuración. ¿Cambiarla? (s/n): ").strip().lower() != "s":
        return
    token = pedir_token()
    mi_id = pedir_id(token)
    url, clave = pedir_hoja()
    print(f"5. Modelo de Ollama. Pulsa Enter para usar {MODELO_RECOMENDADO},")
    modelo = input("   o escribe otro (por ejemplo lfm3): ").strip() or MODELO_RECOMENDADO
    DATOS.mkdir(exist_ok=True)
    archivo.write_text(json.dumps({"token": token, "mi_id": mi_id, "url": url, "clave": clave,
                                   "modelo": modelo}, indent=2), encoding="utf-8")
    archivo.chmod(0o600)
    print("Configuración guardada en datos/config.json. No la compartas nunca.")


if __name__ == "__main__":
    main()
