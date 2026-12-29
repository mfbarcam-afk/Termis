# Installation from scratch

Everything is free. Follow the steps in order.

## 1. Create your Telegram bot

1. In Telegram, open **@BotFather** (the one with the blue tick).
2. Send `/newbot`, give it a name and a username ending in `bot`.
3. It gives you a **token**. Keep it and show it to nobody: whoever has it controls your bot.

## 2. Prepare your sheet (better from a computer)

1. Create a new spreadsheet in Google Sheets.
2. Go to **Extensions → Apps Script**.
3. Delete what is there and paste the whole content of [`sheet/Code.gs`](../sheet/Code.gs).
4. Set `TIME_ZONE` to yours. If you want to be greeted by name, write it in `const NAME = "";`. Save.
5. At the top, choose the **`setUp`** function and press **Run**.
6. Google asks for permission. Since the script is yours and not verified, a warning appears: **Advanced → Go to (your project)**.
7. Your **key** appears in the **Execution log**. Copy it.
8. **Deploy → New deployment → Web app**. Execute as: **Me**. Who has access: **Anyone**.
9. Copy the **address** that ends in `/exec`.

The address is public, but without the key it does nothing. Don't publish either of them.

Now put your schedule in the `Schedule` tab and your exercise in `Exercise`: they come with examples.

## 3. Prepare the phone

1. Install **[F-Droid](https://f-droid.org)**, and from F-Droid install **Termux** and **Termux:Boot**. Don't use the Google Play versions.
2. Open Termux:Boot once.
3. In Android settings, turn off battery saving for Termux and Termux:Boot. Some brands also need **autostart** allowed.
4. Set the phone to the same time zone as the sheet.

## 4. Install

Connect to wifi, open Termux and type:

```
pkg update && pkg install git
git clone https://github.com/mfbarcam-afk/Termis
cd Termis
bash install.sh
```

The installer asks for the token, for a code that you send to your bot, the `/exec` address, the key and the model. At the end it downloads the model (between 1 and 3 GB).

## 5. Check

Send `/help` to your bot.

## Security

- Don't share the sheet with anyone: whoever can edit it can see the key.
- Don't publish screenshots showing the token, the key, the `/exec` address or your expenses.
- **If the token leaks:** send `/revoke` to @BotFather.
- **If the key leaks:** in Apps Script, **Project settings → Script properties**, delete `KEY` and run `setUp` again.
- In both cases, then run `python configure.py` and `bash start.sh`.

## If something fails

| What happens | What to check |
|---|---|
| The bot doesn't answer | `tail -20 data/bot.log` and then `bash start.sh` |
| "The sheet couldn't do it" | That the deployment allows "Anyone" |
| You changed the sheet code and nothing changes | **Deploy → Manage deployments → pencil → New version** |
| The AI doesn't answer | `tail -20 data/ollama.log`; try a smaller model |
| It stops working after a while | Android is closing Termux: check the battery settings (step 3) |

Before copying a log to ask for help, check that it contains no keys or addresses.
