# Tu configuración. Se crea con "python configurar.py" y no se sube a GitHub
import json, os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = Path(os.environ.get("JARVIS_DATOS", RAIZ / "datos"))  # claves, estado y registros
ARCHIVO = DATOS / "config.json"

if not ARCHIVO.exists():
    raise SystemExit("Falta la configuración. Ejecuta: python configurar.py")

_config = json.loads(ARCHIVO.read_text(encoding="utf-8"))
TOKEN = _config["token"]    # el de tu bot, te lo da @BotFather
MI_ID = int(_config["mi_id"])  # el único usuario al que contesta el bot
URL = _config["url"]        # dirección de tu Apps Script
CLAVE = _config["clave"]    # la que genera tu hoja
MODELO = _config["modelo"]  # cualquier modelo de Ollama
