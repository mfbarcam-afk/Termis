# Asks for your details, checks them and saves them only on this phone
import getpass, json, os, secrets, urllib.request
from pathlib import Path

DATA = Path(os.environ.get("TERMIS_DATA", Path(__file__).resolve().parent / "data"))
RECOMMENDED_MODEL = "qwen3.5:2b-q4_K_M"


def call(url, data, timeout=60):
    request = urllib.request.Request(url, json.dumps(data).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as r:
        return r.read().decode()


def ask_token():
    while True:
        token = getpass.getpass("1. Paste the @BotFather token (it stays hidden) and press Enter: ").strip()
        try:
            bot = json.loads(call(f"https://api.telegram.org/bot{token}/getMe", {}))["result"]
            print(f"   Bot found: @{bot['username']}")
            return token
        except Exception:
            print("   That token doesn't work. Copy the whole thing and try again.")


# Recognises you with a one-time code, so nobody else can sneak in
def ask_id(token):
    code = str(secrets.randbelow(900000) + 100000)
    while True:
        input(f"2. Send {code} to your bot on Telegram, then press Enter here: ")
        try:
            updates = json.loads(call(f"https://api.telegram.org/bot{token}/getUpdates", {}))["result"]
        except Exception as error:
            print("   I couldn't check (if the bot is already running, stop it).", error)
            continue
        for update in updates:
            message = update.get("message", {})
            if message.get("text", "").strip() == code and message["chat"]["type"] == "private":
                # Marks the messages as read so the bot doesn't answer the code
                call(f"https://api.telegram.org/bot{token}/getUpdates", {"offset": updates[-1]["update_id"] + 1})
                print("   I've recognised you.")
                return message["from"]["id"]
        print("   I can't see that code yet.")


def ask_sheet():
    while True:
        url = input("3. Paste your Apps Script address (it ends in /exec): ").strip()
        if not (url.startswith("https://script.google.com/") and url.endswith("/exec")):
            print("   That isn't an Apps Script address.")  # so the key goes nowhere else
            continue
        key = getpass.getpass("4. Paste the key that the setUp function gave you (it stays hidden): ").strip()
        try:
            answer = call(url, {"action": "last", "key": key})
        except Exception as error:
            print("   I couldn't connect:", error)
            continue
        if answer.startswith(("There is nothing", "Last")):
            print("   The sheet answers.")
            return url, key
        if answer == "Wrong key":
            print("   The key doesn't match.")
        else:
            print("   The sheet doesn't answer as expected. Check that access is set to 'Anyone'.")


def main():
    file = DATA / "config.json"
    if file.exists() and input("There is already a configuration. Change it? (y/n): ").strip().lower() != "y":
        return
    token = ask_token()
    my_id = ask_id(token)
    url, key = ask_sheet()
    print(f"5. Ollama model. Press Enter to use {RECOMMENDED_MODEL},")
    model = input("   or type another one (for example lfm3): ").strip() or RECOMMENDED_MODEL
    DATA.mkdir(exist_ok=True)
    # Created with permissions for you only (0o600)
    with open(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump({"token": token, "my_id": my_id, "url": url, "key": key, "model": model}, f, indent=2)
    file.chmod(0o600)
    print("Configuration saved in data/config.json. Never share it.")


if __name__ == "__main__":
    main()
