# Dow High / Low

Shows the Dow high and low for each of the last 5 trading days.

```
Dow High = (sum of the 30 Dow stocks' daily highs) ÷ Dow divisor
Dow Low  = (sum of the 30 Dow stocks' daily lows)  ÷ Dow divisor
```

Prices come from the FastTrack API.

## FastTrack API setup (one time)

1. Go to https://app.fasttrack.net/signupapi.html and sign up, or sign in with an existing FastTrack login. API access is billed separately from the regular FastTrack app subscription.
2. Pick an API plan.
   - Each Refresh costs about **90 credits**: 30 stocks × 3, because high/low data is billed as "advanced" data.
   - The **Free** plan has 2,000 credits a month, about 22 refreshes.
   - If it's used every trading day, choose **Starter**.
3. Open the Automation Dashboard at https://app.fasttrack.net/myapi.html, create an API key, and copy it.
4. Open DowTracker, paste the key, and click **Save**. The app checks the key right away.

The key is stored encrypted (Windows DPAPI) in `%APPDATA%\HeritageCapital\DowTracker\settings.json`. Only the same Windows user on the same PC can decrypt it.

## Using it

- On open, the app shows the last results. It refreshes on its own at most once per day.
- **Refresh** gets new numbers.
- **Save to Excel** writes `Dow High-Low YYYY-MM-DD.xlsx` to the folder shown next to it. Click **Change…** to pick a different folder, such as a non-OneDrive one.
- **⚙ Settings** has:
  - **Dow divisor**: enter the new value when S&P changes it, usually once or twice a year. Saved numbers are recalculated immediately, with no new download.
  - Save folder.
  - FastTrack API key.
  - **Dow stocks**: the list updates weekly from the SPDR Dow ETF (DIA) holdings file. Click Update to update it now.

## Development

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py                 # run
.venv\Scripts\python tests\test_dowdata.py   # math checks
.venv\Scripts\python tools\make_assets.py    # rebuild logos/icons
.venv\Scripts\pyinstaller DowTracker.spec    # -> dist\DowTracker.exe
```
