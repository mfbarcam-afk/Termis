# Talks to your sheet: expenses, income and reminders
import json, re, urllib.request
from datetime import date, datetime, timedelta
from config import DATA as FOLDER, KEY, URL

CATEGORIES = ["food", "transport", "leisure", "study",
              "clothes", "health", "home", "other"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
NOT_UPDATED = "The sheet is out of date. Deploy the new version of the Apps Script."
HELP = ("Format:\n/remind 18:00 call mum\n/remind tomorrow 9:30 hand in essay\n"
        "/remind 15/01 10:00 exam\n/remind tomorrow buy bread")


def euros(n):
    return ("-" if n < 0 else "") + f"€{abs(n):,.2f}"


# Sends data to your sheet and returns its answer
def send(data):
    data["key"] = KEY
    request = urllib.request.Request(
        URL, json.dumps(data).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as r:
        return r.read().decode()


# Asks the sheet for a text (summary, delete...) and returns it
def ask_sheet(data):
    answer = send(data)
    if answer.lstrip().startswith("<") or not answer.strip():
        return "The sheet couldn't do it."
    return answer


# Decides what to do depending on the command you type
def run_command(text):
    parts = text.split()
    command = parts[0].lower()

    if command in ("/week", "/month"):
        return ask_sheet({"action": "summary", "period": command[1:]})
    if command == "/delete":
        return ask_sheet({"action": "delete"})
    if command == "/today":
        return ask_sheet({"action": "today"})
    if command == "/budget":
        return ask_sheet({"action": "budget"})

    if command == "/remind":
        return remind(text, datetime.now())
    if command == "/reminders":
        return ask_reminder({"action": "list"})
    if command == "/remove":
        if len(parts) != 2 or not parts[1].isdigit():
            return "Format: /remove 2 (the number is shown by /reminders)"
        return ask_reminder({"action": "remove", "number": int(parts[1])})

    example = "/expense 12.50 food pizza" if command == "/expense" else "/income 300 grant"
    if len(parts) < 3:
        return "Format: " + example

    # Turns the amount into a number: 1,200 is a thousand and 12,50 has decimals
    raw = parts[1].lstrip("€")
    raw = raw.replace(",", ".") if re.fullmatch(r"\d+,\d{1,2}", raw) else raw.replace(",", "")
    try:
        amount = float(raw)
    except ValueError:
        return "The amount is not a number."
    if not 0 < amount < 1000000:
        return "Invalid amount."

    if command == "/expense":
        category = parts[2].lower()
        if category not in CATEGORIES:
            return "Invalid category. Use: " + ", ".join(CATEGORIES)
        description = " ".join(parts[3:])
    else:
        category = ""
        description = " ".join(parts[2:])

    answer = send({"type": command[1:].capitalize(), "amount": amount,
                   "description": description, "category": category})
    lines = answer.split("\n")
    if lines[0] != "OK":
        return "Not logged. Check the key and the address."
    message = f"Logged: {command[1:]} of {euros(amount)} ({category or description})"
    # If the sheet sends a budget warning, it goes underneath
    return "\n".join([message] + lines[1:])


# Understands "/remind [today|tomorrow|15/01] [18:00] text"
def read_reminder(command, now):
    words = command.split()[1:]
    today = now.date()
    day = None
    hour = None

    if words:
        first = words[0].lower()
        slash = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?", first)
        if first == "today":
            day = today
        elif first == "tomorrow":
            day = today + timedelta(days=1)
        elif slash:
            number, month, year = slash.groups()
            try:
                if year:
                    day = date(int(year) + (2000 if len(year) == 2 else 0), int(month), int(number))
                else:
                    day = date(today.year, int(month), int(number))
                    if day < today:
                        day = date(today.year + 1, int(month), int(number))
            except ValueError:
                raise ValueError("That date doesn't exist.")
        if day:
            words = words[1:]

    # Accepts "at 9:30"
    if len(words) > 1 and words[0].lower() == "at":
        if re.fullmatch(r"\d{1,2}[:.]\d{2}", words[1]):
            words = words[1:]

    if words:
        clock = re.fullmatch(r"(\d{1,2})[:.](\d{2})", words[0])
        if clock:
            h, m = int(clock.group(1)), int(clock.group(2))
            if h > 23 or m > 59:
                raise ValueError("That time doesn't exist.")
            hour = f"{h:02d}:{m:02d}"
            words = words[1:]

    text = " ".join(words)
    if not text or (day is None and hour is None):
        raise ValueError(HELP)

    moment = None
    if hour:
        h, m = map(int, hour.split(":"))
        if day is None:
            day = today
            if datetime(today.year, today.month, today.day, h, m) <= now:
                day = today + timedelta(days=1)
        moment = datetime(day.year, day.month, day.day, h, m)
    if day < today or (moment and moment <= now):
        raise ValueError("That moment has already passed.")
    return day, hour, text, moment


def remind(command, now):
    try:
        day, hour, text, moment = read_reminder(command, now)
    except ValueError as error:
        return str(error)
    return save_reminder(day, hour, text, moment, now)


# Writes the reminder to the sheet and returns the confirmation
def save_reminder(day, hour, text, moment, now):
    answer = ask_reminder(
        {"action": "remind", "date": day.isoformat(), "time": hour or "", "text": text})
    if answer != "OK":
        return answer

    when = f"{DAYS[day.weekday()]} {day:%d/%m/%Y}"
    if not moment:
        return f"Saved: {when}, {text}.\nNo time: it shows in that day's briefing and in /today."
    alerts = [moment - timedelta(minutes=n) for n in (60, 15, 0)]
    coming = [a.strftime("%H:%M") for a in alerts if a > now]
    if coming:
        detail = "I'll alert you at " + (", ".join(coming[:-1]) + " and " if len(coming) > 1 else "") + coming[-1]
    else:
        detail = "I'll alert you in a moment"
    return f"Saved: {when} at {hour}, {text}.\n{detail}."


# Talks to the sheet and tells the notifier that something changed
def ask_reminder(data):
    answer = ask_sheet(data)
    if answer == "Unknown command":
        return NOT_UPDATED
    if data["action"] != "list":
        (FOLDER / "refresh").touch()
    return answer
