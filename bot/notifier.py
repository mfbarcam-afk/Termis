# Notifier: sends the morning briefing and the reminder alerts
import json, time, urllib.request
from datetime import datetime, timedelta
from config import MY_ID, TOKEN
from sheet import FOLDER, send
from assistant import sunday_summary
import forecast, habits, study, trainer

SENT = FOLDER / "sent.json"
REFRESH = FOLDER / "refresh"  # created by the bot when a reminder changes

WEEKDAY_BRIEFING = "06:00"
WEEKEND_BRIEFING = "08:00"
NOTICE = (60, 15, 0)  # minutes before each reminder (0 = on time)
EVERY = 900           # seconds between sheet checks


def telegram(text):
    data = json.dumps({"chat_id": MY_ID, "text": text[:4000]}).encode()
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage", data,
        {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as r:
        r.read()


def read_sent():
    try:
        return set(json.loads(SENT.read_text()))
    except (OSError, ValueError):
        return set()


def save_sent(sent, now):
    # Only yesterday's and later are kept, so the file doesn't grow
    yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    SENT.write_text(json.dumps(sorted(c for c in sent if c[:10] >= yesterday)))


# Returns the messages due now, each with the marks to record
def due(data, now, sent):
    messages = []
    today = now.strftime("%Y-%m-%d")

    briefing_time = WEEKEND_BRIEFING if now.weekday() >= 5 else WEEKDAY_BRIEFING
    moment = datetime.strptime(f"{today} {briefing_time}", "%Y-%m-%d %H:%M")
    mark = f"{today} briefing"
    if data["date"] == today and now >= moment and mark not in sent:
        late = "(late)\n" if now - moment > timedelta(minutes=10) else ""
        messages.append((late + data["briefing"], [mark]))

    for r in data["reminders"]:
        event = datetime.strptime(f"{r['date']} {r['time']}", "%Y-%m-%d %H:%M")
        base = f"{r['date']} {r['time']} {r['text']}"
        marks = {m: f"{base} {m}" for m in NOTICE}
        if now >= event:
            # It's time (with up to 10 minutes' margin if the phone lags)
            if now - event <= timedelta(minutes=10):
                if marks[0] not in sent:
                    messages.append((f"It's time: {r['time']} {r['text']}", list(marks.values())))
            # Longer ago: only if it was today and no alert arrived
            elif r["date"] == today and not any(c in sent for c in marks.values()):
                messages.append((f"You missed: {r['time']} {r['text']}", list(marks.values())))
            continue
        ready = [m for m in NOTICE if now >= event - timedelta(minutes=m)]
        if ready and marks[min(ready)] not in sent:
            left = max(1, round((event - now).total_seconds() / 60))
            messages.append((f"Reminder in {left} min: {r['time']} {r['text']}",
                             [marks[m] for m in ready]))
    return messages


def main():
    data = None
    next_check = 0
    retry_study = 0
    retry_training = 0
    retry_sunday = 0
    print("Notifier running.")
    while True:
        try:
            now = datetime.now()
            if REFRESH.exists():
                REFRESH.unlink()
                next_check = 0
            if time.time() >= next_check or (data and data["date"] != now.strftime("%Y-%m-%d")):
                next_check = time.time() + 60  # if the network fails, retry in 1 minute
                answer = send({"action": "alerts"})
                try:
                    data = json.loads(answer)
                except ValueError:
                    next_check = time.time() + EVERY
                    raise ValueError("The sheet didn't return the agenda. Check the Apps Script and the key.")
                next_check = time.time() + EVERY
        except Exception as error:
            print("Error while checking:", error)
        try:
            if data:
                now = datetime.now()
                sent = read_sent()
                for text, marks in due(data, now, sent):
                    if marks[0].endswith(" briefing"):
                        try:
                            text += study.for_briefing(now)
                        except Exception as error:
                            print("Error in the study plan:", error)
                        try:
                            if now.weekday() == 0:  # on Mondays, the forecast
                                text += forecast.for_briefing()
                        except Exception as error:
                            print("Error in the forecast:", error)
                        try:
                            text += trainer.for_briefing()
                        except Exception as error:
                            print("Error in the trainer:", error)
                    telegram(text)
                    sent.update(marks)
                    save_sent(sent, now)
                    print("Sent:", marks[0])
                # Sunday from 19:00: summary of the week, only once
                mark = f"{now:%Y-%m-%d} sunday"
                sent = read_sent()
                if now.weekday() == 6 and now.hour >= 19 and mark not in sent and time.time() >= retry_sunday:
                    retry_sunday = time.time() + 600  # if it fails, retry in 10 minutes
                    try:
                        summary = sunday_summary(now)
                        for part, function in (("the trainer", trainer.report), ("the habits", habits.for_sunday)):
                            try:
                                summary += "\n\n" + function(now).strip()
                            except Exception as error:
                                print(f"Error in {part}:", error)
                        telegram(summary.strip())
                        sent.add(mark)
                        save_sent(sent, now)
                    except Exception as error:
                        print("Error in the Sunday summary:", error)
                # After exercise it asks how it went, only once
                mark = f"{now:%Y-%m-%d} workout"
                sent = read_sent()
                if mark not in sent and time.time() >= retry_training:
                    retry_training = time.time() + 600  # check again in 10 minutes
                    try:
                        done, question = trainer.ask(now)
                        if question:
                            telegram(question)
                        if done:
                            sent.add(mark)
                            save_sent(sent, now)
                    except Exception as error:
                        print("Error in the trainer:", error)
                # Every evening it asks about the study sessions, only once
                mark = f"{now:%Y-%m-%d} study"
                sent = read_sent()
                if now.hour >= study.ASK_HOUR and mark not in sent and time.time() >= retry_study:
                    retry_study = time.time() + 600  # if it fails, retry in 10 minutes
                    question = study.ask(now)
                    if question:
                        telegram(question)
                    sent.add(mark)
                    save_sent(sent, now)
        except Exception as error:
            print("Error while alerting:", error)
        time.sleep(10)


if __name__ == "__main__":
    main()
