# Habit detective: compares your spending, study and exercise day by day
# It only counts averages; two things happening together doesn't mean one causes the other
from datetime import date, timedelta
from sheet import euros
import forecast, study, trainer

# ---------- your rules (you can change them) ----------
MIN_DAYS = 28          # without this much data it draws no conclusions
MIN_GROUP = 8          # minimum days on each side of a comparison
CLEAR_DIFFERENCE = 0.2  # 0.2 = under 20 % it isn't considered a difference
LOOKBACK_DAYS = 60     # how far back it looks


# Returns ((money, exercise, study), None) or (None, error message)
def read():
    everything = []
    for module in (forecast, trainer, study):
        data, error = module.read()
        if error:
            return None, error
        everything.append(data)
    return tuple(everything), None


def mean(values):
    return sum(values) / len(values)


# Compares two groups of days. Returns a line of text, or None if days are missing
def compare(title, a_side, b_side, fmt):
    if len(a_side[1]) < MIN_GROUP or len(b_side[1]) < MIN_GROUP:
        return None
    a, b = mean(a_side[1]), mean(b_side[1])
    biggest = max(a, b)
    line = (f"{title}\n  {a_side[0]} ({len(a_side[1])} days): {fmt(a)}\n"
            f"  {b_side[0]} ({len(b_side[1])} days): {fmt(b)}")
    if not biggest or abs(a - b) / biggest < CLEAR_DIFFERENCE:
        line += "\n  No clear difference."
    return line


# Returns (days of data, list of comparisons)
def build(money, exercise, studying, today):
    trained = {h["date"]: h["result"] != "no" for h in exercise["history"]}
    sessions = {}
    for h in studying["done"]:
        sessions.setdefault(h["date"], []).append(h["done"])
    logged = list(trained) + list(sessions)
    if not logged or not money["first"]:
        return 0, []

    # From when there is both money and habit data, until yesterday (today isn't over)
    start = max(date.fromisoformat(max(min(logged), money["first"])), today - timedelta(days=LOOKBACK_DAYS))
    days = [(start + timedelta(days=i)).isoformat() for i in range((today - start).days)]

    # Fixed expenses don't count: they don't depend on what you do that day
    variable, _ = forecast.split(money["transactions"], money["fixed"], today)
    spent = dict.fromkeys(days, 0.0)
    for m in variable:
        if m["type"] == "Expense" and m["date"] in spent:
            spent[m["date"]] += m["amount"]

    studied = {d: any(v) for d, v in sessions.items()}

    def pick(values, marks, side):
        return [values[d] for d in days if d in values and marks.get(d) is side]

    completed = {d: 100 * sum(v) / len(v) for d, v in sessions.items()}
    lines = [
        compare("Daily spending and exercise", ("You train", pick(spent, trained, True)),
                ("You don't train", pick(spent, trained, False)), euros),
        compare("Daily spending and study", ("You study", pick(spent, studied, True)),
                ("You don't study", pick(spent, studied, False)), euros),
        compare("Study completed and exercise", ("You train", pick(completed, trained, True)),
                ("You don't train", pick(completed, trained, False)), lambda x: f"{x:.0f} % of sessions")]
    return len(days), [x for x in lines if x]


def text(days, lines):
    if days < MIN_DAYS:
        return f"Habit detective: I have {days} days of data and I need {MIN_DAYS}."
    if not lines:
        return (f"Habit detective: I can't compare yet. I need at least {MIN_GROUP} days "
                "of each kind (for example, training and not training).")
    return "\n\n".join(["Habit detective"] + lines
                       + ["These are coincidences, not causes. Days with no entries count as €0 spent."])


def report(now):
    data, error = read()
    return error or text(*build(*data, now.date()))


# For the Sunday summary: only shows up once there is something to say
def for_sunday(now):
    data, error = read()
    if error:
        return ""
    days, lines = build(*data, now.date())
    return "\n\n" + text(days, lines) if days >= MIN_DAYS and lines else ""
