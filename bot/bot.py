# The bot: receives your Telegram messages and replies. It only listens to you
import json, time, urllib.request
from assistant import reply_to
from config import MY_ID, TOKEN
from sheet import run_command

TELEGRAM = f"https://api.telegram.org/bot{TOKEN}/"
COMMANDS = ("/expense", "/income", "/week", "/month", "/delete", "/budget",
            "/today", "/remind", "/reminders", "/remove")
HELP = """Just talk to me. For example:
- I spent 12 on a pizza
- remind me tomorrow at 9 to call home
- what's on today
- how am I doing with money
- study plan
- forecast
- how am I doing with exercise
- my habits"""


def call(method, data, timeout=30):
    request = urllib.request.Request(
        TELEGRAM + method, json.dumps(data).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as r:
        return json.load(r)


def respond(text):
    command = text.split()[0].lower()
    if command in ("/start", "/help"):
        return HELP
    if command in COMMANDS:
        return run_command(text)
    return reply_to(text)


def handle(message):
    text = message.get("text")
    if not text or not text.strip():
        return
    chat = message["chat"]["id"]
    if chat != MY_ID:
        print("Ignored a message from another user")
        return
    try:
        answer = respond(text)
    except Exception as error:
        print("Error while replying:", error)
        answer = "I couldn't do that. Check the connection and try again."
    call("sendMessage", {"chat_id": chat, "text": answer[:4000]})


def main():
    offset = 0
    print("Bot running. Ctrl+C to stop it.")
    while True:
        try:
            updates = call("getUpdates", {"offset": offset, "timeout": 50}, 60)
            for update in updates["result"]:
                offset = update["update_id"] + 1
                handle(update.get("message", {}))
        except Exception as error:
            print("Error:", error)
            time.sleep(5)


if __name__ == "__main__":
    main()
