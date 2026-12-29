# Termis: a personal assistant on an old phone

A Telegram bot that runs **on your own Android phone**, with a local AI model, and stores your data in **your own Google Sheet**. No paid servers.

> The Spanish version, which is the one originally built and used on a real phone, is in the [`spanish` branch](https://github.com/mfbarcam-afk/Termis/tree/spanish).

## What it does

| | Example of what you write |
|---|---|
| Expenses and income, with budgets | `I spent 12 on a pizza` |
| Reminders, with alerts 60 and 15 minutes before and on time | `remind me tomorrow at 9 to call home` |
| Morning briefing: schedule, exercise and reminders | arrives on its own |
| Study plan that spreads topics across your free slots | `study plan` |
| Month-end forecast | `will I make it to the end of the month?` |
| Trainer that raises the difficulty little by little | `how am I doing with exercise` |
| Habit detective: spending, study and exercise | `my habits` |
| Chat with the AI | `what is inflation` |

## How it works

```mermaid
flowchart LR
    T[Your Telegram] <--> B[Bot on your phone<br>Termux + Python]
    B <--> O[Local AI<br>Ollama]
    B <--> H[Your Google Sheet<br>Apps Script]
```

The main idea: **sums and dates are done by the code, not by the AI.** The model only understands phrases and chats, and the bot asks for confirmation before logging anything.

## Installation

You need a 64-bit Android phone (ideally with 6 GB of RAM or more), Telegram and a Google account.

**Follow the [step-by-step guide](docs/installation.md).** Then read [how to use it](docs/usage.md) and [how to adapt it](docs/customization.md).

## Which AI model to use

You can use **any [Ollama](https://ollama.com/library) model** that fits on your phone. As a guide, these are the ones I tested with 27 phrases **in Spanish**, using the Spanish version:

| Model | Download | Phrases understood | Time per phrase |
|---|---|---|---|
| `lfm3` | 1.1 GB | 18 of 27 | 8 s |
| `qwen3.5:2b` | 2.7 GB | 23 of 27 | 11 s |
| `qwen3.5:2b-q4_K_M` (recommended) | 1.9 GB | 23 of 27 | 9 s |

Measured on a Xiaomi 11 Lite 5G with 7 GB of RAM. **The English phrases have not been measured yet**, and another phone will give different results. To measure yours:

```
python bot/benchmark.py model-name
```

## Privacy and limits

- The AI runs on the phone. Your messages do go through **Telegram**, and your data is stored in **Google Sheets**: not everything is local. Keeping the data only on the phone would be possible by changing the code, but it isn't done today.
- The bot only answers your Telegram user.
- Your keys are kept in `data/config.json`, which is not uploaded to GitHub.
- It is designed for a student: euros, day/month dates and Madrid time by default. You can adapt it.
- The AI makes mistakes. The forecast and the study plan are only a guide.

## A starter project

This is a learning project: a way to learn to use AI, compare models, get comfortable with the terminal and servers, and collect your own data in a simple, semi-local way.

## Credits

A project by [mfbarcam-afk](https://github.com/mfbarcam-afk), developed with the help of Claude (Anthropic). [MIT](LICENSE) licence.
