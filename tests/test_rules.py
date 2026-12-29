# Tests of the rules, without internet or keys. Usage: python -m unittest discover tests
import json, os, sys, tempfile, unittest
from datetime import date, datetime
from pathlib import Path

folder = Path(tempfile.mkdtemp())
(folder / "config.json").write_text(json.dumps(
    {"token": "x", "my_id": 1, "url": "http://localhost:1", "key": "x", "model": "x"}))
os.environ["TERMIS_DATA"] = str(folder)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bot"))

import assistant, forecast, phrases, study, trainer

NOW = datetime(2026, 1, 5, 10, 0)  # a Monday


class Phrases(unittest.TestCase):
    def when(self, text):
        return phrases.understand(text, NOW)[:3]

    def test_written_numbers(self):
        self.assertEqual(phrases.figures("at six"), "at 6")
        self.assertEqual(phrases.figures("twenty euros"), "20 euros")
        self.assertEqual(phrases.figures("one hundred and twenty euros"), "120 euros")
        self.assertEqual(phrases.figures("one of them"), "one of them")
        self.assertEqual(phrases.figures("in one hour"), "in 1 hour")

    def test_date_and_time(self):
        self.assertEqual(self.when("tomorrow at 9 to call home"), (date(2026, 1, 6), "09:00", "call home"))
        self.assertEqual(self.when("on Friday at 5pm to hand in the essay"),
                         (date(2026, 1, 9), "17:00", "hand in the essay"))
        self.assertEqual(self.when("at half past 5 to leave"), (date(2026, 1, 5), "17:30", "leave"))
        self.assertEqual(self.when("on 15th of March to vote"), (date(2026, 3, 15), None, "vote"))
        self.assertEqual(self.when("15/01 the exam"), (date(2026, 1, 15), None, "the exam"))
        self.assertEqual(self.when("in half an hour to stretch"), (date(2026, 1, 5), "10:30", "stretch"))

    def test_errors(self):
        for text in ("at 25 to sleep", "on 31/02 to go", "to call home"):
            with self.assertRaises(ValueError):
                self.when(text)


class Money(unittest.TestCase):
    def test_amounts(self):
        self.assertEqual(assistant.find_amount("i received 1,200 euros")[0], 1200)
        self.assertEqual(assistant.find_amount("i paid €1,250.50")[0], 1250.5)
        self.assertEqual(assistant.find_amount("i paid 12,50")[0], 12.5)
        self.assertEqual(assistant.find_category("i spent 12 on a pizza"), "food")

    def test_who_pays_is_not_the_description(self):
        self.assertIn("(private lessons)", assistant.reply_to("they paid me 45 for the private lessons", NOW))
        self.assertIn("under food (dinner)", assistant.reply_to("I paid 40 for dinner and Ana owes me", NOW))

    def test_phrase_to_question(self):
        self.assertIn("expense of €12.00 under food (pizza)", assistant.reply_to("I spent 12 on a pizza", NOW))
        self.assertIn("income of €20.00", assistant.reply_to("my grandma gave me 20 euros", NOW))
        self.assertIn("How much", assistant.reply_to("I paid", NOW))
        self.assertIn("Tuesday 06/01/2026 at 09:00, call mum",
                      assistant.reply_to("can you remind me tomorrow at nine to call mum?", NOW))


class Study(unittest.TestCase):
    def test_warns_when_it_does_not_fit(self):
        data = {"slots": {"Monday": [["08:00", "09:00"]]}, "done": [],
                "exams": [{"subject": "A", "date": "2026-01-13", "topics": "5", "difficulty": 1}]}
        plan, warnings = study.build(data, date(2026, 1, 5))
        self.assertEqual(len(plan), 2)
        self.assertIn("doesn't fit", warnings[0])

    def test_midterm_and_final_do_not_share_topics(self):
        data = {"slots": {"Monday": [["08:00", "12:00"]]},
                "done": [{"date": "2026-01-05", "subject": "A", "task": "Topic 1", "done": True}],
                "exams": [{"subject": "A", "date": "2026-01-10", "topics": "1", "difficulty": 1},
                          {"subject": "A", "date": "2026-06-10", "topics": "1", "difficulty": 1}]}
        plan, _ = study.build(data, date(2026, 1, 12))
        self.assertIn("Topic 1", [s["task"] for s in plan])


class Forecast(unittest.TestCase):
    def test_fixed_costs_are_not_averaged(self):
        data = {"today": "2026-01-10", "first": "2026-01-01", "limits": {},
                "fixed": [{"type": "Expense", "amount": 200}],
                "transactions": [
                    {"date": "2026-01-01", "type": "Income", "amount": 500, "category": ""},
                    {"date": "2026-01-02", "type": "Expense", "amount": 200, "category": "home"},
                    {"date": "2026-01-03", "type": "Expense", "amount": 50, "category": "leisure"}]}
        result = forecast.build(data)
        self.assertEqual(result["average"], 5)
        self.assertEqual(result["balance"], 500 - 250 - 5 * 21)


class Trainer(unittest.TestCase):
    def level(self, *results):
        history = [{"date": f"2026-01-{i:02d}", "routine": "Strength", "result": r}
                   for i, r in enumerate(results, 1)]
        return trainer.state(history, "Strength")[0]

    def test_goes_up_after_two_easy_in_a_row(self):
        self.assertEqual(self.level("easy", "easy"), 1)
        self.assertEqual(self.level("easy", "pain", "easy"), 0)


if __name__ == "__main__":
    unittest.main()
