# Trainer: asks how the exercise went and raises the difficulty little by little
# This code does the maths; the AI is not involved
import json, re
from datetime import date, timedelta
from sheet import FOLDER, NOT_UPDATED, ask_sheet

# ---------- your rules (you can change them) ----------
EASY_TO_LEVEL_UP = 2  # "easy" answers in a row to go up one level
MAX_LEVEL = 5         # limit, so you don't overdo it
# What each level adds, depending on the routine's name: (word, amount, text)
STEPS = [("strength", 1, "rep(s) on each exercise"),
         ("interval", 1, "set(s) of 200 m"),
         ("run", 3, "minutes"),
         ("jog", 5, "minutes")]

QUESTION = FOLDER / "workout_question.json"  # what is waiting for your answer
ANSWERS = {"easy": "easy", "very easy": "easy", "good": "good", "fine": "good", "normal": "good",
           "hard": "hard", "very hard": "hard", "tough": "hard",
           "pain": "pain", "it hurts": "pain", "it hurt": "pain",
           "no": "no", "skipped": "no", "i didn't": "no", "i didn't do it": "no"}


# Returns (data, None) or (None, error message)
def read():
    answer = ask_sheet({"action": "training"})
    if answer == "Unknown command":
        return None, NOT_UPDATED
    try:
        return json.loads(answer), None
    except ValueError:
        return None, answer


# Goes through a routine's history and returns (level, times done, last result)
def state(history, routine):
    level = streak = done = 0
    last = ""
    for h in sorted(history, key=lambda x: x["date"]):
        if h["routine"] != routine or h["result"] == "no":
            continue
        done += 1
        last = h["result"]
        streak = streak + 1 if last == "easy" else 0
        if streak >= EASY_TO_LEVEL_UP:
            level = min(level + 1, MAX_LEVEL)
            streak = 0
    return level, done, last


def step(routine, level):
    for word, amount, text in STEPS:
        if word in routine.lower():
            return f"+{amount * level} {text}"
    return "a bit more than at the start"


# What gets added to the morning briefing
def for_briefing():
    data, error = read()
    if error or not data["routine"]:
        return ""
    level, _, last = state(data["history"], data["routine"])
    lines = []
    if level:
        lines.append(f"{data['routine']}, level {level}: {step(data['routine'], level)}.")
    if last == "pain":
        lines.append("There was pain last time: take it easy today and stop if it comes back.")
    return "\n\nTrainer\n" + "\n".join(lines) if lines else ""


# The question after exercise. Returns (done, message):
# done=False means it isn't time yet and it has to check again later
def ask(now):
    data, error = read()
    if error:
        raise ValueError(error)
    today = now.date().isoformat()
    routine, end = data["routine"], data["end"]
    if not routine or not end or re.search(r"\brest\b", routine.lower()):
        return True, None
    if any(h["date"] == today for h in data["history"]):
        return True, None
    if f"{now:%H:%M}" < end:
        return False, None
    QUESTION.write_text(json.dumps({"date": today, "routine": routine}, ensure_ascii=False), encoding="utf-8")
    return True, f"How was {routine}?\nReply: easy, good, hard, pain or no (if you didn't do it)."


# Your answer. Returns None if you are talking about something else
def respond(plain, now):
    result = ANSWERS.get(plain.strip(" .!"))
    if not result:
        return None
    try:
        saved = json.loads(QUESTION.read_text(encoding="utf-8"))
        day = date.fromisoformat(saved["date"])
        routine = saved["routine"]
    except (OSError, ValueError, KeyError):
        return None
    if now.date() - day > timedelta(days=1):
        return None
    data, error = read()
    if error:
        return "I couldn't log it. Answer me again in a moment."
    before = state(data["history"], routine)[0]
    if ask_sheet({"action": "log_workout", "date": day.isoformat(),
                  "routine": routine, "result": result}) != "OK":
        return "I couldn't log it. Answer me again in a moment."
    QUESTION.unlink()
    after = state(data["history"] + [{"date": day.isoformat(), "routine": routine,
                                      "result": result}], routine)[0]
    if result == "no":
        return "Logged: not today. Next time, then."
    if result == "pain":
        return "Logged. I won't raise anything. If the pain continues, see a physio or a doctor."
    if after > before:
        return f"Logged. You go up to level {after} in {routine}: {step(routine, after)}."
    return "Logged."


def progress_text(data, today):
    since = (today - timedelta(days=6)).isoformat()
    week = [h for h in data["history"] if h["date"] >= since and h["result"] != "no"]
    lines = ["Exercise", f"Sessions done in the last 7 days: {len(week)}."]
    for routine in sorted({h["routine"] for h in data["history"]}):
        level, done, _ = state(data["history"], routine)
        if done:
            lines.append(f"{routine}: {done} in total, level {level}.")
    return "\n".join(lines)


def report(now):
    data, error = read()
    return error or progress_text(data, now.date())
