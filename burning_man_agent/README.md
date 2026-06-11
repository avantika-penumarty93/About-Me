# 🔥 Burning Man Camp Planning Agent

Automates the entire camp research process for Burning Man — scrapes every registered camp, visits each website, analyzes with Claude AI, and gives you a ranked dashboard with a full trip plan.

## What it does

1. **Scrapes** every registered theme camp from burningman.org for the current year
2. **Visits** each camp's own website for additional details
3. **Analyzes** with Claude AI: amenities, pricing, work-shift requirements, availability
4. **Matches** camps to YOUR criteria (budget, must-haves, work tolerance)
5. **Generates** a full trip plan with itemized budget breakdown + packing list
6. **Emails** camps with personalized questions about anything unanswered

## Quick start

```bash
pip install -r requirements.txt
playwright install chromium
cp .env.example .env  # add your ANTHROPIC_API_KEY
streamlit run app.py  # opens at http://localhost:8501
```

## Deploy free on Streamlit Cloud

1. Push to GitHub
2. Go to streamlit.io/cloud → New app → select this repo → `app.py`
3. Add secrets: `ANTHROPIC_API_KEY`, `EMAIL_SENDER`, `EMAIL_PASSWORD`
4. Deploy

## Year-agnostic by design

The year auto-detects. URL auto-constructs:
```
https://burningman.org/black-rock-city/black-rock-city-{YEAR}/{YEAR}-camps/
```
To override: set `BURN_YEAR=2027` in `.env`. Nothing else to change.

## CLI

```bash
python main.py                  # scrape + analyze + dry-run emails
python main.py --max-camps 20   # quick test
python main.py --skip-scrape    # re-analyze from cache
python main.py --send-emails    # actually send emails
```

## Amenities tracked (12 total)

⚡ Electricity | 🚿 Shower | ⛱️ Shade | ⛺ Tent | 🛏️ Bed | 🍽️ Meals | ❄️ A/C | 🚌 RV | 📶 WiFi | 🔒 Storage | 🚐 Shuttle | 🍹 Bar

## Contributing

Fork → branch off main → PR. No direct pushes to main.

## License

MIT
