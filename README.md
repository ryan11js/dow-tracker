# Dow High / Low

Shows the Dow high and low for each of the last 5 trading days.

```
Dow High = (sum of the 30 Dow stocks' daily highs) ÷ Dow divisor
Dow Low  = (sum of the 30 Dow stocks' daily lows)  ÷ Dow divisor
```

Prices come from the **FastTrack CLI**, which is included with a regular FastTrack
account (no separate API plan or key).

## First run

The app walks through this by itself:

1. If FastTrack isn't installed, click **Install FastTrack**. The app downloads FastTrack's
   installer, checks it is signed by Investors FastTrack, and installs it for the current
   Windows user (no admin needed).
2. Click **Open FastTrack sign-in**, sign in on the web page, check that it shows the same
   code as the app, and approve. The sign-in is saved by FastTrack for this Windows user.

## How it gets the data

The app runs a saved FastTrack export ("setup") named
**DowTracker - Dow high and low, last 5 trading days**:

- Source: FastTrack's `Index-Dow Jones Industrials` family (FastTrack keeps the 30 members current)
- Data: daily High and Low, last 5 trading days, `Ticker,Date,High,Low` CSV

If the setup is missing (first run, or deleted on the website) the app creates it again.
Each refresh is the same as:

```
fasttrack run <setup id> --out <file> --force
```

A run is about 4 KB of the 200 MB monthly download allowance, so the app refreshes every
time it opens.

## Using it

- **Refresh** gets new numbers.
- **Save to Excel…** asks where to save the file. The workbook has two sheets:
  - **Dow High-Low**: date, Dow High, Dow Low
  - **FastTrack Data**: the CSV from the FastTrack export, unchanged
- **⚙ Settings** has:
  - **Dow divisor**: enter the new value when S&P changes it (usually once or twice a year).
    Saved numbers are recalculated immediately.
  - **FastTrack**: which account is signed in, and **Sign in again**.
  - **Dow stocks**: the 30 stocks in the last export.

Settings are in `%APPDATA%\HeritageCapital\DowTracker\settings.json`.

## Development

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py                 # run
.venv\Scripts\python tests\test_dowdata.py   # math + Excel checks
.venv\Scripts\python tools\make_assets.py    # rebuild logos/icons
.venv\Scripts\pyinstaller DowTracker.spec    # -> dist\DowTracker.exe
```

Useful FastTrack commands: `fasttrack auth status`, `fasttrack setups`, `fasttrack doctor`.
