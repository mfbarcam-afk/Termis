# Pregunta tus datos, los comprueba y los guarda solo en este móvil
import getpass, json, os, secrets, urllib.request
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


# Te reconoce por un código de un solo uso, para que nadie más pueda colarse
def pedir_id(token):
    codigo = str(secrets.randbelow(900000) + 100000)
    while True:
        input(f"2. Escribe {codigo} a tu bot en Telegram y después pulsa Enter aquí: ")
        try:
            respuesta = json.loads(pedir(f"https://api.telegram.org/bot{token}/getUpdates", {}))["result"]
        except Exception as error:
            print("   No he podido mirar (si el bot ya está en marcha, páralo).", error)
            continue
        for novedad in respuesta:
            mensaje = novedad.get("message", {})
            if mensaje.get("text", "").strip() == codigo and mensaje["chat"]["type"] == "private":
                # Marca los mensajes como leídos para que el bot no conteste al código
                pedir(f"https://api.telegram.org/bot{token}/getUpdates", {"offset": respuesta[-1]["update_id"] + 1})
                print("   Te he reconocido.")
                return mensaje["from"]["id"]
        print("   No veo ese código todavía.")


def pedir_hoja():
    while True:
        url = input("3. Pega la dirección de tu Apps Script (acaba en /exec): ").strip()
        if not (url.startswith("https://script.google.com/") and url.endswith("/exec")):
            print("   Esa no es una dirección de Apps Script.")  # así la clave no va a otro sitio
            continue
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
    # Se crea ya con permisos de solo tú (0o600)
    with open(os.open(archivo, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump({"token": token, "mi_id": mi_id, "url": url, "clave": clave, "modelo": modelo}, f, indent=2)
    archivo.chmod(0o600)
    print("Configuración guardada en datos/config.json. No la compartas nunca.")


if __name__ == "__main__":
    main()
