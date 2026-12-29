# Benchmark: does the model on your phone understand what you mean?
# It logs nothing in the sheet. It only asks the model and counts correct answers.
# The phrases use student slang: change them for your own
import json, sys, time, urllib.request
from config import DATA as FOLDER, MODEL

URL = "http://localhost:11434/api/chat"

INSTRUCTIONS = """You classify a student's messages for their assistant. Reply only with JSON.

intent:
- reminder: wants to be reminded or to note something they have to do
- expense: has paid or spent money
- income: has received money
- money: asks how they are doing with money
- agenda: asks what they have to do today
- chat: anything else

amount: euros of the expense or income; if there is none, 0.
category (expenses only): food, transport, leisure, study, clothes, health, home or other; if not an expense, "".
period (money only): "week" if it is about the week; otherwise "month".

Examples:
"don't let me forget to water the plants" -> reminder
"8 euros gone on the bus" -> expense, 8, transport
"my aunt slipped me 50" -> income, 50
"am I all right for cash?" -> money, month
"any plans for me" -> agenda
"I got an 8 in maths" -> chat"""

SCHEMA = {"type": "object", "properties": {
    "intent": {"type": "string", "enum": ["reminder", "expense", "income", "money", "agenda", "chat"]},
    "amount": {"type": "number"},
    "category": {"type": "string", "enum": ["", "food", "transport", "leisure", "study", "clothes", "health", "home", "other"]},
    "period": {"type": "string", "enum": ["", "week", "month"]}},
    "required": ["intent", "amount", "category", "period"]}

# (phrase, correct intent, details that must also be right)
CASES = [
    ("remind me tomorrow at 9 to call mum", "reminder", {}),
    ("remember that I have to hand in the essay on Friday", "reminder", {}),
    ("don't let me forget the dentist tomorrow at 5", "reminder", {}),
    ("note that there's a micro exam on Monday", "reminder", {}),
    ("jot it down: buy bread this afternoon", "reminder", {}),
    ("I need to remember to pay the gym on Thursday", "reminder", {}),
    ("the bike repair shop stung me for 40 euros", "expense", {"amount": 40, "category": ["transport"]}),
    ("I blew 25 quid on a night out", "expense", {"amount": 25, "category": ["leisure"]}),
    ("I bought a t-shirt for 15 euros", "expense", {"amount": 15, "category": ["clothes"]}),
    ("I spent 12.50 on a pizza", "expense", {"amount": 12.5, "category": ["food"]}),
    ("I paid 30 for the gym", "expense", {"amount": 30, "category": ["health", "leisure"]}),
    ("I dropped twelve euros on a course book", "expense", {"amount": 12, "category": ["study"]}),
    ("I got 300 from my grant", "income", {"amount": 300}),
    ("my grandparents gave me 20 euros", "income", {"amount": 20}),
    ("150 just landed in my account", "income", {"amount": 150}),
    ("I won 10 euros in a bet with a mate", "income", {"amount": 10}),
    ("they paid me 45 for the private lessons", "income", {"amount": 45}),
    ("how am I doing for money this month", "money", {"period": "month"}),
    ("how am I doing for money this week", "money", {"period": "week"}),
    ("how skint am I", "money", {}),
    ("what's on today", "agenda", {}),
    ("what do I have to do today", "agenda", {}),
    ("anything for today?", "agenda", {}),
    ("what is inflation", "chat", {}),
    ("tell me a joke", "chat", {}),
    ("I won the padel match", "chat", {}),
    ("I'm dead tired", "chat", {}),
]


def ask(phrase):
    data = {"model": MODEL, "stream": False, "think": False, "format": SCHEMA,
            "options": {"temperature": 0, "num_ctx": 2048},
            "messages": [{"role": "system", "content": INSTRUCTIONS},
                         {"role": "user", "content": phrase}]}
    request = urllib.request.Request(URL, json.dumps(data).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as r:
        return json.loads(json.load(r)["message"]["content"])


def correct(output, intent, details):
    if output.get("intent") != intent:
        return False
    for key, expected in details.items():
        value = output.get(key)
        if key == "category":
            if value not in expected:
                return False
        elif value != expected:
            return False
    return True


def main():
    global MODEL
    if len(sys.argv) > 1:  # to try another one: python bot/benchmark.py lfm3
        MODEL = sys.argv[1]
    print(f"Model: {MODEL}. {len(CASES)} phrases, it takes a few minutes.")
    hits, intents, times, lines = 0, 0, [], []
    for number, (phrase, intent, details) in enumerate(CASES, 1):
        start = time.time()
        try:
            output = ask(phrase)
        except Exception as error:
            output = {"error": str(error)}
        times.append(time.time() - start)
        good = correct(output, intent, details)
        hits += good
        intents += output.get("intent") == intent
        line = f"{number:2} {'OK  ' if good else 'FAIL'} {times[-1]:4.0f}s  {phrase}"
        if not good:
            line += f"\n      said: {json.dumps(output, ensure_ascii=False)}"
        print(line, flush=True)
        lines.append(line)
    total = len(CASES)
    typical = sorted(times)[total // 2]
    result = (f"RESULT: {hits}/{total} fully correct, {intents}/{total} correct intent, "
              f"typical time {typical:.0f} s")
    print(result)
    (FOLDER / "benchmark_results.txt").write_text("\n".join(lines + [result]), encoding="utf-8")


if __name__ == "__main__":
    main()
