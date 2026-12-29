# The assistant: understands what you say, asks before saving and replies
# 1) Clear cases are solved by the code, instantly
# 2) Everything else goes to the AI on the phone
import json, re, urllib.request
import forecast, habits, study, trainer
from datetime import date, datetime, timedelta
from config import MODEL
from sheet import CATEGORIES, DAYS, FOLDER, NOT_UPDATED, ask_sheet, euros, run_command, save_reminder
from phrases import Missing, clean, figures, understand

PENDING = FOLDER / "pending.json"   # what is waiting for your answer
MISTAKES = FOLDER / "mistakes.txt"  # what it got wrong, to improve it
CHAT = FOLDER / "chat.json"         # the latest chat messages
MEMORY = timedelta(minutes=30)
EXPIRES = timedelta(minutes=10)

WEEKDAY = "|".join(d.lower() for d in DAYS)
HEY = r"^\W*(?:(?:hey|jarvis|termis)\W+)?"

# ---------- patterns ----------
AGENDA = re.compile(r"\b(?:what(?:'s| is) (?:on|for) today|what do i (?:have|need) (?:to do )?today"
                    r"|what have i got today|anything (?:on |for )?today|what(?:'s| is) my (?:day|plan)(?: like| for)?"
                    r"(?: today)?)\W*$")
MONEY = re.compile(r"\bhow am i doing (?:this (?:month|week)|(?:with|for) money|money[- ]wise)"
                   r"|\bhow much (?:money )?(?:have i (?:got )?(?:left|spent)|do i have left|did i spend|i(?:'ve| have) spent)"
                   r"|\b(?:am i|i'm|i am) (?:so |really )?(?:broke|skint)\b|\bhow (?:broke|skint) am i\b")
REMIND = re.compile(r"\b(?:remind me|(?<!you )remember(?= that\b| to\b)|note(?: down)?(?= that\b)|don't let me forget"
                    r"|don't forget|set (?:me )?a reminder|write (?:it |this )?down|jot (?:it |this )?down"
                    r"|i (?:have|need) to remember)\b")
_HAS_MONEY = r"(?= (?:€ ?\d|\d[\d.,]* ?(?:€|euros?\b|quid\b|from\b)))"
EXPENSE = re.compile(r"\b(?:i(?:'ve| have)? (?:just )?(?:spent|paid|bought|blew|dropped|forked out)|it cost me|cost me"
                     r"|they charged me|i was charged)\b")
INCOME = re.compile(r"\b(?:i(?:'ve| have)? (?:just )?(?:got paid|received|earned|(?:got|made|won)" + _HAS_MONEY + r")"
                    r"|i was paid|(?:(?:they|he|she)(?: have| has|'ve)? )?(?:paid|gave|sent|transferred) me(?: back)?)\b")
# With these, if you don't say the amount, it asks you
NEEDS_AMOUNT = re.compile(r"\b(?:spent|paid)$")
# Includes the word before ("Ana owes me", "and they have to pay me back")
IOU = re.compile(r"(?:\s*\b(?:and|but)\b)?(?:\s*\b\w+)?\s*\b(?:(?:has|have|needs?) to pay me back"
                 r"|(?:will|is going to|are going to) pay me back|owes? me(?: back)?)\b")

CURRENCY = r"(?:€|euros?\b|eur\b|quid\b)"
FIGURE = r"(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:[.,]\d{1,2})?)"  # accepts 1,200.50

WORDS = {
    "food": "pizza food eat lunch dinner breakfast burger kebab supermarket groceries coffee sandwich snack",
    "transport": "bus metro underground train petrol fuel taxi uber bike scooter parking garage tram",
    "leisure": "party cinema movie movies drinks bar club concert beer beers game games leisure",
    "study": "book books photocopies notes tuition course degree study university stationery",
    "clothes": "shirt t-shirt trousers pants jeans trainers sneakers hoodie jacket shoes clothes",
    "health": "gym pharmacy doctor dentist physio medicine health",
    "home": "rent electricity water internet flat detergent house home bills",
}


def find_category(plain):
    found = [(r.start(), category)
             for category, words in WORDS.items()
             for r in re.finditer(r"\b(?:%s)\b" % words.replace(" ", "|"), plain)]
    return min(found)[1] if found else "other"


def to_number(text):
    if re.fullmatch(r"\d+,\d{1,2}", text):
        return float(text.replace(",", "."))  # 12,50
    return float(text.replace(",", ""))       # 1,200


# Returns (amount, the piece of the phrase it takes up) or (None, None)
def find_amount(plain):
    for pattern in (r"€ ?" + FIGURE, FIGURE + r" ?" + CURRENCY,
                    r"(?<![\d:/.,])" + FIGURE + r"(?![\d:/]|[.,]\d)"):
        r = re.search(pattern, plain)
        if r:
            return to_number(r[1]), r.span()
    return None, None


# What is left of the phrase once the verb and the amount are removed
def description_of(message, plain, gaps):
    letters = list(message)
    for a, b in sorted(gaps, reverse=True):
        letters[a:b] = " "
    text = " ".join("".join(letters).split()).strip(" ,.;:!?")
    text = re.sub(r"^(?:(?:on|of|in|for|from|a|an|some|the|my|that|but|and)\b\s*)+", "", text, flags=re.I)
    text = re.sub(r"(?:\s*\b(?:on|of|in|for|from|and|but))+$", "", text, flags=re.I)
    return text.strip(" ,.;:")


def save_pending(data, now):
    data["created"] = now.isoformat()
    PENDING.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def log_mistake(original, reason):
    with MISTAKES.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%d/%m %H:%M} | {original} | {reason}\n")


DAY = re.compile(r"\bwhat(?:'s| is| do i have| have i got)(?: (?:to do|on|planned))?(?: (?:for|on))? "
                 rf"(day after tomorrow|tomorrow|{WEEKDAY})\W*$")
WEEK = re.compile(r"\bwhat(?:'s| is| do i have| have i got)(?: (?:to do|on|planned|coming up))?(?: for)? "
                  r"(?:this week|next week|these days)\W*$")
LIST = re.compile(r"\b(?:what reminders|my reminders|pending reminders|list (?:the )?reminders)\b")
REMOVE = re.compile(HEY + r"(?:remove|delete|erase|cancel)\b(.*)$", re.S)
FORGET = re.compile(r"\b(?:forget|clear|delete) (?:the |our )?(?:chat|conversation)\b")
FILLER = {"it", "the", "of", "from", "to", "about", "that", "my", "a", "an", "reminder", "reminders",
          "alert", "alerts", "please", "one", "this", "for"}

QUESTION = re.compile(r"^\W*(?:and )?(?:what is|what are|what's|what does|why|how does|how do|which is|who is"
                      r"|explain|give me an example|tell me)\b")
STUDY = re.compile(HEY + r"(?:study|(?:show |tell )?(?:me )?(?:my |the )?study plan"
                   r"|what (?:do i (?:have|need) to|should i) study(?: today| tomorrow| this week)?)\W*$")
FORECAST = re.compile(HEY + r"(?:(?:show |give )?(?:me )?(?:my |the |a )?(?:month[- ]end )?forecast"
                      r"|will i (?:make|get) (?:it )?(?:to )?(?:the )?end of (?:the )?month"
                      r"|will (?:my |the )?money last(?: (?:until|to))?(?: the)?(?: end of (?:the )?month| month)?"
                      r"|how will i end the month)\W*$")
TRAINING = re.compile(HEY + r"(?:training|workouts?|my progress"
                      r"|how am i doing (?:with|at) (?:my |the )?(?:exercise|training|workouts?|sport))\W*$")
HABITS = re.compile(HEY + r"(?:habits|(?:show |tell )?(?:me )?my habits|habit detective)\W*$")


# Of the unanswered questions, the most recent one goes first
def newest_first(modules):
    return sorted(modules, key=lambda m: m.QUESTION.stat().st_mtime if m.QUESTION.exists() else 0, reverse=True)


# ---------- queries and deletions ----------
def date_of(word, today):
    if word == "tomorrow":
        return today + timedelta(days=1)
    if word == "day after tomorrow":
        return today + timedelta(days=2)
    days = [d.lower() for d in DAYS]
    return today + timedelta(days=(days.index(word) - today.weekday()) % 7 or 7)


def show_day(day):
    answer = ask_sheet({"action": "day", "date": day.isoformat()})
    return NOT_UPDATED if answer == "Unknown command" else answer


# Pending reminders, as the sheet lists them (without the number)
def sheet_reminders():
    lines = ask_sheet({"action": "list"}).split("\n")
    return [r[1] for r in (re.match(r"\d+\. (.*)", line) for line in lines) if r]


def coming_up(now, days=7):
    until = now.date() + timedelta(days=days)
    found = [d for d in sheet_reminders() if datetime.strptime(d[:10], "%d/%m/%Y").date() <= until]
    if not found:
        return "You have no reminders in the next 7 days."
    return "Reminders for the next 7 days\n" + "\n".join(found)


def sunday_summary(now):
    return "\n\n".join(["Sunday summary",
                        ask_sheet({"action": "summary", "period": "week"}),
                        ask_sheet({"action": "budget"}),
                        coming_up(now)])


def request_removal(rest, original, now):
    words = [p for p in re.findall(r"\w+", rest) if p not in FILLER]
    last = "last" in words
    if last and "reminder" not in rest:
        answer = ask_sheet({"action": "last"})
        if not answer.startswith("Last"):
            return answer
        save_pending({"type": "delete_last", "original": original}, now)
        return answer + "\nShall I delete it? Reply yes or no."
    if not words or last:
        return "What should I remove? For example: remove the dentist one, or delete the last expense."
    found = [d for d in sheet_reminders()
             if all(re.search(rf"\b{p}", clean(d)) for p in words)]
    if not found:
        # "remove a doubt for me" is not about reminders
        if not re.search(r"\b(?:reminder|alert|about)", rest):
            return chat(original, now)
        return f"I can't find any reminder with \"{' '.join(words)}\"."
    if len(found) == 1:
        save_pending({"type": "remove", "description": found[0], "original": original}, now)
        return f"Remove this one? {found[0]}\nReply yes or no."
    save_pending({"type": "choose", "options": found, "original": original}, now)
    options = "\n".join(f"{i}. {d}" for i, d in enumerate(found, 1))
    return f"There are several. Which one should I remove? Tell me the number.\n{options}"


def remove(description):
    found = sheet_reminders()
    if description not in found:
        return "That reminder is no longer there."
    answer = ask_sheet({"action": "remove", "number": found.index(description) + 1})
    (FOLDER / "refresh").touch()
    return answer


# ---------- chat with memory ----------
def ollama(messages, schema=None):
    data = {"model": MODEL, "stream": False, "think": False,
            "options": {"num_ctx": 2048}, "messages": messages}
    if schema:
        data["format"] = schema
        data["options"]["temperature"] = 0
    request = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(data).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as r:
        return json.load(r)["message"]["content"]


def chat(message, now):
    try:
        saved = json.loads(CHAT.read_text(encoding="utf-8"))
        fresh = now - datetime.fromisoformat(saved["time"]) <= MEMORY
        previous = saved["messages"] if fresh else []
    except (OSError, ValueError, KeyError):
        previous = []
    system = ("Answer in English, in under 100 words. "
              "If you don't know something, say so. Don't make up figures or examples.")
    new = {"role": "user", "content": message[:600]}
    try:
        answer = ollama([{"role": "system", "content": system}] + previous + [new])
    except Exception as error:
        print("Model error:", error)
        return "The AI didn't answer. Try again in a moment."
    previous = (previous + [new, {"role": "assistant", "content": answer[:600]}])[-6:]
    CHAT.write_text(json.dumps({"time": now.isoformat(), "messages": previous}, ensure_ascii=False),
                    encoding="utf-8")
    return answer


# ---------- confirmation questions ----------
def propose_transaction(data, now):
    save_pending(data, now)
    if data["amount"] is None:
        return "How much did you pay?" if data["type"] == "expense" else "How much did you get?"
    if data["type"] == "expense":
        text = f"Shall I log an expense of {euros(data['amount'])} under {data['category']}"
    else:
        text = f"Shall I log an income of {euros(data['amount'])}"
    if data["description"]:
        text += f" ({data['description']})"
    text += "?"
    if data.get("iou"):
        text += "\nTomorrow at 12:00 I'll remind you that they owe you."
    tail = ", no, or another category." if data["type"] == "expense" else " or no."
    return text + "\nReply yes" + tail


def propose_reminder(rest, original, now):
    try:
        day, hour, text, _ = understand(rest, now)
    except Missing as error:
        save_pending({"type": "incomplete", "rest": rest, "original": original}, now)
        return "What should I remember, and when?" if not rest.strip(" ,.:") else str(error).split(" Example")[0]
    except ValueError as error:
        return str(error)
    save_pending({"type": "reminder", "date": day.isoformat(), "time": hour,
                  "text": text, "original": original}, now)
    when = f"{DAYS[day.weekday()]} {day:%d/%m/%Y}" + (f" at {hour}" if hour else " (no time)")
    return f"Shall I save {when}, {text}?\nReply yes or no."


def carry_out(data, now):
    if data["type"] == "reminder":
        day = date.fromisoformat(data["date"])
        moment = None
        if data["time"]:
            moment = datetime.combine(day, datetime.strptime(data["time"], "%H:%M").time())
        return save_reminder(day, data["time"], data["text"], moment, now)
    amount = f"{data['amount']:.2f}"
    if data["type"] == "expense":
        answer = run_command(f"/expense {amount} {data['category']} {data['description']}")
    else:
        answer = run_command(f"/income {amount} {data['description'] or 'income'}")
    if data.get("iou") and answer.startswith("Logged"):
        tomorrow = now.date() + timedelta(days=1)
        description = data["description"] or euros(data["amount"])
        moment = datetime.combine(tomorrow, datetime.min.time()).replace(hour=12)
        answer += "\n" + save_reminder(tomorrow, "12:00", f"You're owed money: {description}", moment, now)
    return answer


YES = ("yes", "y", "yeah", "yep", "ok", "okay", "sure")
NO = ("no", "nope", "cancel", "nothing", "none")


# Your answer to an earlier question. Returns None if you are talking about something else
def answer_pending(data, message, plain, now):
    word = plain.strip(" .!,")
    if data["type"] == "incomplete":
        if word in NO:
            return "OK, I won't save anything."
        if REMIND.search(plain) or EXPENSE.search(plain) or INCOME.search(plain):
            return None
        joined = (data["rest"] + " " + message).strip()
        try:
            understand(joined, now)
        except ValueError:
            return None
        return propose_reminder(joined, data["original"], now)

    if data["type"] in ("remove", "delete_last", "choose"):
        if word in NO:
            return "OK, I won't delete anything."
        if data["type"] == "choose":
            if word.isdigit() and 1 <= int(word) <= len(data["options"]):
                return remove(data["options"][int(word) - 1])
            return None
        if word in YES + ("delete it", "remove it", "yes, delete it", "yes, remove it"):
            if data["type"] == "delete_last":
                return ask_sheet({"action": "delete"})
            return remove(data["description"])
        return None

    money = data["type"] in ("expense", "income")
    if money and data["amount"] is None:
        amount, _ = find_amount(plain)
        if amount is None or len(plain.split()) > 4:
            return None
        data["amount"] = amount
        return propose_transaction(data, now)

    if word in YES + ("save it", "yes, save it", "correct"):
        return carry_out(data, now)

    if money:
        # Corrections: "no, it's leisure" or "no, it was 30"
        short = len(plain.split()) <= 5
        new = [c for c in CATEGORIES if re.search(rf"\b{c}\b", plain)]
        amount, _ = find_amount(plain)
        changed = data["type"] == "expense" and short and new
        if changed:
            data["category"] = new[0]
        if short and amount is not None:
            data["amount"] = amount
            changed = True
        if changed:
            log_mistake(data["original"], f"corrected: {message}")
            return propose_transaction(data, now)

    if word in NO + ("don't save it", "wrong"):
        log_mistake(data["original"], f"said no to: {data['type']}")
        return "OK, I won't save anything."
    return None


# ---------- the AI, only for what the code doesn't recognise ----------
INSTRUCTIONS = """You classify a student's messages for their assistant. Reply only with JSON.
intent:
- reminder: wants to be reminded or to note something they have to do
- expense: has paid or spent money
- income: has received money
- money: asks how they are doing with money
- agenda: asks what they have to do today
- chat: anything else
amount: euros of the expense or income; if there is none, 0.
Examples:
"what's the plan" -> agenda
"my aunt slipped me 50" -> income, 50
"bus pass renewal is due on Tuesday" -> reminder
"I got an 8 in maths" -> chat"""
SCHEMA = {"type": "object", "properties": {
    "intent": {"type": "string", "enum": ["reminder", "expense", "income", "money", "agenda", "chat"]},
    "amount": {"type": "number"}}, "required": ["intent", "amount"]}


def ask_model(message):
    return json.loads(ollama([{"role": "system", "content": INSTRUCTIONS},
                              {"role": "user", "content": message}], SCHEMA))


def summary(plain):
    return ask_sheet({"action": "summary", "period": "week" if "week" in plain else "month"})


# Always returns an answer: chat is handled here too, with memory
def reply_to(message, now=None):
    now = now or datetime.now()
    message = figures(message)  # "at six" -> "at 6"
    plain = clean(message)

    pending_before = None
    if PENDING.exists():
        try:
            data = json.loads(PENDING.read_text(encoding="utf-8"))
            fresh = now - datetime.fromisoformat(data["created"]) <= EXPIRES
        except (ValueError, KeyError):
            fresh = False
        PENDING.unlink()
        if fresh and "type" in data:
            answer = answer_pending(data, message, plain, now)
            if answer is not None:
                return answer
            pending_before = data

    for module in newest_first([study, trainer]):
        answer = module.respond(plain, now)
        if answer is not None:
            return answer

    amount, gap = find_amount(plain)
    expense, income = EXPENSE.search(plain), INCOME.search(plain)
    iou = IOU.search(plain)

    if FORGET.search(plain):
        CHAT.unlink(missing_ok=True)
        return "Done, I've forgotten our chat."
    order = REMOVE.search(plain)
    if order:
        return request_removal(order[1], message, now)

    # Questions: answered without confirmation (and anything pending keeps waiting)
    query = None
    day = DAY.search(plain)
    if STUDY.search(plain):
        query = study.plan_text(now)
    elif FORECAST.search(plain):
        query = forecast.report()
    elif TRAINING.search(plain):
        query = trainer.report(now)
    elif HABITS.search(plain):
        query = habits.report(now)
    elif day:
        query = show_day(date_of(day[1], now.date()))
    elif WEEK.search(plain):
        query = coming_up(now)
    elif LIST.search(plain):
        query = ask_sheet({"action": "list"})
    elif AGENDA.search(plain):
        query = ask_sheet({"action": "today"})
    elif MONEY.search(plain) and amount is None:
        query = summary(plain)
    if query is not None:
        if pending_before:
            save_pending(pending_before, now)
            query += "\n\n(I'm still waiting for your answer to the previous question.)"
        return query

    # Money coming in or going out
    verb = expense or income
    if verb and (amount is not None or NEEDS_AMOUNT.search(verb[0])):
        kind = "expense" if expense else "income"
        gaps = [verb.span()] + ([gap] if gap else []) + ([iou.span()] if iou else [])
        return propose_transaction(
            {"type": kind, "amount": amount, "original": message, "iou": bool(iou and expense),
             "category": find_category(plain), "description": description_of(message, plain, gaps)}, now)

    # Reminders
    alert = REMIND.search(plain)
    if alert:
        a, b = alert.span()
        rest = (message[:a] + " " + message[b:]).strip(" ,.:;?")
        rest = re.sub(r"\b(?:(?:can|could|would) you|please)\b", "", rest, flags=re.I)
        rest = re.sub(r"^\W*(?:hey|hi|hello|jarvis|termis)\b[ ,]*", "", rest, flags=re.I).strip(" ,.:;?")
        return propose_reminder(rest, message, now)

    # Knowledge questions: straight to chat, without classifying
    if QUESTION.search(plain):
        return chat(message, now)

    # Everything else: the AI
    try:
        output = ask_model(message)
        intent = output["intent"]
    except Exception as error:
        print("Model error:", error)
        return chat(message, now)
    if intent == "money":
        return summary(plain)
    # If it mentions a future day, it isn't asking about today
    future = re.search(rf"\btomorrow\b|\bnext week\b|\b(?:on|next) (?:{WEEKDAY})\b", plain)
    if intent == "agenda" and not future:
        return ask_sheet({"action": "today"})
    if intent in ("reminder", "agenda"):
        # Without a day or time it isn't a reminder: it's chat (the clear ones are handled above)
        try:
            understand(message, now)
        except Missing as error:
            if str(error).startswith("When"):
                return chat(message, now)
        except ValueError:
            pass
        return propose_reminder(message, message, now)
    # The code extracts the amount, so the AI can't make up figures
    # Without an amount it only asks if the phrase is about money
    about_money = re.search(r"paid|\bpay|spen[dt]|earn|receiv|euro|€|money|cash|cost|charg|bought", plain)
    if intent in ("expense", "income") and (amount is not None or about_money):
        return propose_transaction(
            {"type": intent, "amount": amount, "original": message, "iou": False,
             "category": find_category(plain),
             "description": description_of(message, plain, [gap] if gap else [])}, now)
    return chat(message, now)
