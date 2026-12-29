# Under the hood

| File | What it does |
|---|---|
| `bot/bot.py` | Receives the Telegram messages |
| `bot/assistant.py` | Understands the phrase: rules first, and if they are not enough, the AI |
| `bot/phrases.py` | Dates, times and written numbers |
| `bot/sheet.py` | Talks to the sheet |
| `bot/notifier.py` | Everything that arrives without you asking |
| `bot/study.py`, `forecast.py`, `trainer.py`, `habits.py` | One feature each |
| `bot/benchmark.py` | Measures how much a model understands |
| `sheet/Code.gs` | Reads and writes the sheet |

## Design decisions

- **Rules before AI.** Common requests are solved instantly, with nothing made up.
- **The AI doesn't do sums.** Amounts, dates and totals come from the code.
- **Confirmation before saving.** A misunderstanding doesn't reach the sheet.
- **No external libraries.** Standard Python only.

## Tests

```
python -m unittest discover tests
```
