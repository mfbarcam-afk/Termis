# Your settings. Created with "python configure.py" and never uploaded to GitHub
import json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("TERMIS_DATA", ROOT / "data"))  # keys, state and logs
FILE = DATA / "config.json"

if not FILE.exists():
    raise SystemExit("No configuration found. Run: python configure.py")

_config = json.loads(FILE.read_text(encoding="utf-8"))
TOKEN = _config["token"]        # your bot's token, given by @BotFather
MY_ID = int(_config["my_id"])   # the only user the bot answers to
URL = _config["url"]            # your Apps Script address
KEY = _config["key"]            # the one your sheet generates
MODEL = _config["model"]        # any Ollama model
