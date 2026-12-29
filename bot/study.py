# Study plan: spreads each exam's topics across your "Study" slots
# This code does the maths; the AI is not involved
import json, re
from datetime import date, timedelta
from sheet import DAYS, FOLDER, NOT_UPDATED, ask_sheet

# ---------- your rules (you can change them) ----------
SESSION_MINUTES = 50  # how long a study session lasts
BREAK_MINUTES = 10    # break between sessions in the same slot
REVIEW_DAYS = 2       # days before the exam kept for review
REVIEWS = 2           # review sessions per subject
ASK_HOUR = 21         # when it asks whether you have studied

QUESTION = FOLDER / "study_question.json"  # what is waiting for your "yes" or "no"


# Returns (data, None) or (None, error message)
def read():
    answer = ask_sheet({"action": "study"})
    if answer == "Unknown command":
        return None, NOT_UPDATED
    try:
        return json.loads(answer), None
    except ValueError:
        return None, answer


# The sessions an exam needs: each topic as many times as its difficulty
def tasks(exam):
    topics = exam["topics"].strip()
    if topics.isdigit():
        topics = [f"Topic {i}" for i in range(1, int(topics) + 1)]
    else:
        topics = [t.strip() for t in topics.split(",") if t.strip()]
    times = exam["difficulty"]
    return [t if times == 1 else f"{t} ({i}/{times})" for t in topics for i in range(1, times + 1)]


# The sessions that fit in a day, taken from the "Study" slots of your schedule
def sessions_of(slots, day):
    sessions = []
    for start, end in slots.get(DAYS[day.weekday()], []):
        h, m = map(int, start.split(":"))
        current = h * 60 + m
        h, m = map(int, end.split(":"))
        last = h * 60 + m
        while current + SESSION_MINUTES <= last:
            sessions.append(f"{current // 60:02d}:{current % 60:02d}")
            current += SESSION_MINUTES + BREAK_MINUTES
    return sessions


# Returns (plan, warnings). The plan is a list of sessions sorted by date
def build(data, today):
    answered = {h["date"] for h in data["done"]}
    exams = []
    for e in data["exams"]:
        day = date.fromisoformat(e["date"])
        if day <= today:
            continue
        name = e["subject"]
        # What you studied for an earlier exam of the same subject doesn't count for this one
        previous = max((o["date"] for o in data["exams"]
                        if o["subject"] == name and o["date"] < e["date"]), default="")
        done = {(h["subject"], h["task"]) for h in data["done"] if h["done"] and h["date"] > previous}
        exams.append({
            "name": name, "date": day, "review_from": day - timedelta(days=REVIEW_DAYS),
            "topics": [t for t in tasks(e) if (name, t) not in done],
            "reviews": [r for r in (f"Review {i}" for i in range(1, REVIEWS + 1)) if (name, r) not in done]})
    exams.sort(key=lambda e: e["date"])
    if not exams:
        return [], []

    # All the free slots from today until the last exam
    free = []
    day = today
    while day < exams[-1]["date"]:
        if not (day == today and today.isoformat() in answered):
            free += [(day, hour) for hour in sessions_of(data["slots"], day)]
        day += timedelta(days=1)

    plan, tight = [], set()
    for i, (day, hour) in enumerate(free):
        open_exams = [e for e in exams if day < e["date"]]
        # In an exam's review days that exam rules: first what is missing, then review
        chosen = next((e for e in open_exams if day >= e["review_from"] and (e["topics"] or e["reviews"])), None)
        if not chosen:
            chosen = choose([e for e in open_exams if e["topics"] and day < e["review_from"]], free[i:])
        if not chosen:
            continue
        if chosen["topics"]:
            task = chosen["topics"].pop(0)
            if day >= chosen["review_from"]:
                tight.add(chosen["name"])
        else:
            task = chosen["reviews"].pop(0)
        plan.append({"date": day, "time": hour, "subject": chosen["name"], "task": task})

    warnings = []
    for e in exams:
        left = len(e["topics"])
        if left:
            how_many = "1 session" if left == 1 else f"{left} sessions"
            warnings.append(f"Watch out: {e['name']} doesn't fit before the exam: {how_many} left over.")
        elif e["name"] in tight:
            warnings.append(f"Watch out: {e['name']} is tight, some topics fall on the review days.")
    return plan, warnings


# Which subject goes in the current slot
def choose(candidates, free):
    if not candidates:
        return None
    today = free[0][0]

    def slots_until(e):
        return sum(1 for d, _ in free if today <= d < e["review_from"])

    # 1) If some deadline has no margin left, the closest exam rules (they are sorted by date)
    for e in candidates:
        pending = sum(len(o["topics"]) for o in candidates if o["review_from"] <= e["review_from"])
        if pending >= slots_until(e):
            return candidates[0]
    # 2) With margin, they alternate: the one with most sessions for its remaining slots wins
    return max(candidates, key=lambda e: len(e["topics"]) / max(slots_until(e), 1))


def line(s):
    return f"{s['time']} {s['subject']}: {s['task']}"


def plan_text(now):
    data, error = read()
    if error:
        return error
    extra = []
    if data.get("bad"):
        rows = ", ".join(str(f) for f in data["bad"])
        extra.append(f"I don't understand rows {rows} in Exams. Check date, topics and difficulty.")
    plan, warnings = build(data, now.date())
    if not plan:
        return "\n".join(extra or ["No sessions. Add your exams to the Exams tab of the sheet."])
    lines = ["Study plan (next 7 days)"]
    day = None
    for s in plan:
        if s["date"] >= now.date() + timedelta(days=7):
            break
        if s["date"] != day:
            day = s["date"]
            lines += ["", f"{DAYS[day.weekday()]} {day:%d/%m}"]
        lines.append(line(s))
    if warnings or extra:
        lines += [""] + warnings + extra
    return "\n".join(lines)


def of_today(data, now):
    return [s for s in build(data, now.date())[0] if s["date"] == now.date()]


# What gets added to the morning briefing
def for_briefing(now):
    data, error = read()
    if error:
        return ""
    sessions = of_today(data, now)
    return "\n\nStudy plan\n" + "\n".join(line(s) for s in sessions) if sessions else ""


# The evening question (or None if there was nothing to study today)
def ask(now):
    data, error = read()
    if error:
        raise ValueError(error)
    sessions = of_today(data, now)
    if not sessions:
        return None
    items = [{"subject": s["subject"], "task": s["task"]} for s in sessions]
    QUESTION.write_text(json.dumps({"date": now.date().isoformat(), "sessions": items},
                                   ensure_ascii=False), encoding="utf-8")
    options = "\n".join(f"{i}. {s['subject']}: {s['task']}" for i, s in enumerate(items, 1))
    return (f"Have you studied today?\n{options}\n\n"
            "Reply yes (everything), no (nothing) or the numbers you did, for example: 1")


# Your answer to the evening question. Returns None if you are talking about something else
def respond(plain, now):
    try:
        saved = json.loads(QUESTION.read_text(encoding="utf-8"))
        day = date.fromisoformat(saved["date"])
        sessions = saved["sessions"]
    except (OSError, ValueError, KeyError):
        return None
    if now.date() - day > timedelta(days=1):
        return None
    word = plain.strip(" .!")
    total = len(sessions)
    if word in ("yes", "all", "yes, all", "everything"):
        done = set(range(1, total + 1))
    elif word in ("no", "none", "nothing"):
        done = set()
    elif re.fullmatch(r"\d{1,2}(?:(?:\s*(?:,|and)\s*|\s+)\d{1,2})*", word):
        done = {int(n) for n in re.findall(r"\d+", word)}
        if not done <= set(range(1, total + 1)):
            return f"There are only {total}. Reply yes, no or the numbers you did."
    else:
        return None
    rows = [dict(s, done=i in done) for i, s in enumerate(sessions, 1)]
    answer = ask_sheet({"action": "log_study", "date": day.isoformat(), "rows": rows})
    if answer != "OK":
        return "I couldn't log it. Answer me again in a moment."
    QUESTION.unlink()
    missing = total - len(done)
    if not missing:
        return f"Logged: {total} of {total}. Well done."
    return f"Logged: {len(done)} of {total}. I'll move what is left to the next slots."
