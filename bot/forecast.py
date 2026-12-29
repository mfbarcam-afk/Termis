# Month-end forecast: given what you have spent, how much you will have left
# This code does the maths; the AI is not involved
import calendar, json
from datetime import date, timedelta
from sheet import NOT_UPDATED, ask_sheet, euros

# ---------- your rules (you can change them) ----------
AVERAGE_DAYS = 30  # how many days back it uses for your daily spending
MIN_DAYS = 7       # with fewer days of data, it warns that it is unreliable


# Returns (data, None) or (None, error message)
def read():
    answer = ask_sheet({"action": "forecast"})
    if answer == "Unknown command":
        return None, NOT_UPDATED
    try:
        return json.loads(answer), None
    except ValueError:
        return None, answer


# Takes out of each month the entries that are a fixed expense or income (same type and amount)
# Returns (variable entries, fixed ones still to be logged this month)
def split(transactions, fixed, today):
    variable, unused = [], {}
    for m in transactions:
        month = m["date"][:7]
        left = unused.setdefault(month, list(fixed))
        same = next((f for f in left if f["type"] == m["type"] and abs(f["amount"] - m["amount"]) < 0.005), None)
        if same:
            left.remove(same)
        else:
            variable.append(m)
    return variable, unused.get(today.isoformat()[:7], list(fixed))


def build(data):
    today = date.fromisoformat(data["today"])
    transactions, fixed = data["transactions"], data["fixed"]
    month = today.isoformat()[:7]
    remaining = calendar.monthrange(today.year, today.month)[1] - today.day
    variable, pending = split(transactions, fixed, today)

    def total_of(entries, kind):
        return sum(m["amount"] for m in entries if m["type"] == kind)

    # Days of data: since your first entry, no more than AVERAGE_DAYS
    first = date.fromisoformat(data["first"]) if data["first"] else today
    days = min(AVERAGE_DAYS, (today - first).days + 1)
    since = (today - timedelta(days=days - 1)).isoformat()
    recent = [m for m in variable if m["type"] == "Expense" and m["date"] >= since]
    average = sum(m["amount"] for m in recent) / days

    this_month = [m for m in transactions if m["date"][:7] == month]
    income = total_of(this_month, "Income") + total_of(pending, "Income")
    spent = total_of(this_month, "Expense")
    fixed_pending = total_of(pending, "Expense")
    expected = spent + fixed_pending + average * remaining

    # Categories that, at this pace, will go over budget
    over = []
    for category, limit in data["limits"].items():
        already = sum(m["amount"] for m in this_month if m["type"] == "Expense" and m["category"] == category)
        pace = sum(m["amount"] for m in recent if m["category"] == category) / days
        total = already + pace * remaining
        if total > limit + 0.005:
            over.append((category, total, limit))

    # If it isn't enough, roughly the day the money runs out
    balance = income - expected
    runs_out = None
    if income and balance < 0:
        margin = income - spent - fixed_pending
        runs_out = today.day + int(margin // average) if margin > 0 and average else today.day
    return {"remaining": remaining, "days": days, "average": average, "income": income, "spent": spent,
            "fixed_pending": fixed_pending, "expected": expected, "balance": balance,
            "runs_out": runs_out, "over": over}


def text(data):
    if not data["first"]:
        return "I don't have any entries to calculate with yet."
    r = build(data)
    lines = ["Month-end forecast",
             f"Spent this month: {euros(r['spent'])}",
             f"Fixed costs still to pay: {euros(r['fixed_pending'])}",
             f"Average daily spending: {euros(r['average'])} ({r['remaining']} days left)",
             f"Expected total spending: {euros(r['expected'])}"]
    if not r["income"]:
        lines.append("There is no income this month, so I can't tell whether you'll make it.")
    elif r["balance"] >= 0:
        lines.append(f"Income this month: {euros(r['income'])}")
        lines.append(f"You'll make it. You should have about {euros(r['balance'])} left.")
    else:
        lines.append(f"Income this month: {euros(r['income'])}")
        lines.append(f"You won't make it: you'll be about {euros(-r['balance'])} short. "
                     f"At this pace the money runs out around day {r['runs_out']}.")
    for category, total, limit in r["over"]:
        lines.append(f"Watch out: {category} is heading for {euros(total)}, with a limit of {euros(limit)}.")
    if r["days"] < MIN_DAYS:
        lines.append(f"Not very reliable: only {r['days']} day(s) of data.")
    if data.get("bad"):
        lines.append("I don't understand rows " + ", ".join(map(str, data["bad"])) + " in Fixed.")
    return "\n".join(lines)


def report():
    data, error = read()
    return error or text(data)


# What gets added to Monday's briefing
def for_briefing():
    data, error = read()
    return "" if error else "\n\n" + text(data)
