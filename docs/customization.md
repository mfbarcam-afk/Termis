# How to adapt it

After changing any file, restart:

```
bash start.sh
```

| You want to change | Where |
|---|---|
| AI model | `data/config.json`, `model` line (first: `ollama pull name`) |
| Model always loaded | `start.sh`, `OLLAMA_KEEP_ALIVE` line (then: `pkill -f "ollama serve"` and start) |
| Briefing time and how early alerts arrive | `bot/notifier.py` |
| Length of study sessions and time of the question | `bot/study.py` |
| How many days the forecast uses | `bot/forecast.py` |
| How exercise difficulty rises | `bot/trainer.py` |
| When a habit difference is clear | `bot/habits.py` |
| Words for each category and ways of speaking | `bot/assistant.py` |
| Your name and time zone | `sheet/Code.gs` (and deploy a new version) |
