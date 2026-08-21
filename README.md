# Client Brief Bot

A Telegram bot that collects project briefs from clients and files them straight into Airtable and Google Sheets — replacing the form-that-nobody-fills-in.

## Why

A brief sent as a PDF form comes back half-empty, in a week, or never. A conversation in a chat the client already has open comes back the same day.

This bot runs the intake as a dialogue, validates answers as they arrive, and writes structured records to the tools the team already uses — so nothing needs re-typing afterwards.

## Architecture

```
bot/
  config.py        environment configuration
  di.py            dependency wiring
  states.py        FSM states for the interview
  keyboards.py     inline keyboards
  handlers/
    start.py           entry point and main flow
    profile_quick.py   short-form intake path
  storage/
    airtable.py        Airtable records API
    airtable_meta.py   schema introspection - field names resolved at runtime
    google_sheets.py   Sheets export
prompts/           question sets and LLM instructions
```

`airtable_meta.py` is worth pointing at: instead of hardcoding Airtable field IDs, it reads the base schema at runtime and maps by name. The table can be restructured without redeploying the bot.

## Stack

Python · aiogram · Airtable API · Google Sheets API · Upstash Redis (FSM state) · OpenAI API

## Running it

```bash
cp .env.example .env      # BOT_TOKEN, AIRTABLE_API_KEY, AIRTABLE_BASE_ID, OPENAI_API_KEY, UPSTASH_REDIS_*
pip install -r requirements.txt
python -m bot
```

Google Sheets export additionally needs a service account JSON — not included in this repository.

## License

MIT
