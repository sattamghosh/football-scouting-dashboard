# Football Player Performance & Scouting Dashboard

**Live app:** https://football-scouting-dashboard-mnubd2j8yca9e3m2xkohf8.streamlit.app/
*(free hosting: if the app has been idle it may ask you to wake it, which takes about 30 seconds)*

![Dashboard screenshot](dashboard.png)

A scouting tool built around one question: *if a club wants to sign a midfielder, which players offer the best value based on what they actually did on the pitch?* It ranks players, compares them side by side, and flags players whose market value is below what a model expects for their output, age and club level. A budget slider limits results to players a club could afford.

## What it does

| Component | What it does |
|---|---|
| Player ranking | Scores players from goals per 90, assists per 90, availability and discipline, with adjustable weights |
| Player comparison | Radar chart, stat table and market value history for any selected players |
| Performance analysis | Per-90 production and availability for every player-season over the last 10 seasons |
| Scouting intelligence | A value model that flags players valued below the model's estimate, filtered by score, age and value ratio |
| Dashboard | Streamlit app with Plotly charts, SQL-backed filters and a budget cap |

## Data
- Transfermarkt data compiled by David Cariboo on Kaggle ("Football Data from Transfermarkt"): appearances, players, clubs, competitions and market valuations.
- Scope: first-tier domestic league matches from 2016/17 to 2025/26 across 14 leagues, giving 69,282 player-season rows (the Big 5 leagues are the app's default).
- The raw files are too large for this repository. `player_seasons_scored.csv.gz` and `value_history.csv.gz` are the processed outputs of the two notebooks.

## How it works
1. **`football_01_data_prep.ipynb`** builds one row per player, season, league and club: minutes, goals, assists, cards, per-90 rates, availability (share of team minutes) and market value at the start and end of each season. Seasons run July to June, with a correction for matches delayed by COVID in 2019/20. Nothing is discarded; players under 900 minutes are flagged, not removed.
2. **`football_02_value_model.ipynb`** fits a ridge regression of log market value on age, league, sub-position, output, minutes and the average value of the player's club mates. Predictions are out-of-sample (cross-validation grouped by player). The model explains about 88% of the variation in market value (R² of about 0.88), and estimates are typically within a factor of 1.5 of the real value. The notebook also contains the SQL analysis.
3. **`app.py`** loads the scored table, filters it with SQL (SQLite), scores players with user-chosen weights, and draws the charts. **`scouting.py`** holds the scoring and query logic.

## Scouting logic
- **Score (0 to 100):** goals per 90, assists per 90, availability and discipline (fewer cards) are each converted to a percentile against all players with 900+ minutes in the same season and sub-position, across all leagues, then combined using the weights set in the sidebar. Scores are therefore relative to role and are not comparable across sub-positions.
- **Undervalued flag:** a player is flagged when the score is high (default 60 or more) and market value is at least 1.25 times below the model's value, within a chosen age limit.
- **Why 900 minutes:** per-90 rates from a few minutes of play are noise (a one-minute substitute who scores once records 90 goals per 90), so rates are only trusted for players with 900 or more minutes. The threshold can be changed in the app.

## Example findings
- **Pedri, 2025/26:** one of the best central midfielders in the Big 5 for assists per 90, but valued at about €150M against a model value of about €66M, with 62% availability. Strong player, weak value signing.
- **Pablo Sarabia, 2016/17 (budget up to €20M):** a score of about 75 at €15M against a model value of about €25M, the best affordable attacking midfielder in La Liga that season.
- **Score depends on weighting:** Neymar's 2017/18 rank moves from 27th to 6th among Big 5 midfielders when the availability weight is set to zero, because he played only about half of PSG's minutes.

## Limitations
- The data contains goals, assists, minutes, cards and market value only. There are no tackles, passes, pressures or expected goals, so the tool says little about defensive or creative quality and works best for attacking and central midfielders.
- Each player has a single position taken from his current Transfermarkt profile, not a per-season position. Players listed as attacking midfielders (for example Neymar) appear under Midfield, not Attack.
- Market value is Transfermarkt's estimate, not a transfer fee. Club level strongly drives value, so a flagged player may simply play for a smaller club. A flag is a reason to watch video, not to sign someone.
- The dashboard shows one season at a time. Contract expiry dates reflect the data snapshot and apply to the latest season only.
- Leagues outside the 14 covered (for example the Saudi Pro League and Brazilian leagues) are not in the data.

## Run it yourself
```
pip install -r requirements.txt
streamlit run app.py
```
To rebuild the data, run the two notebooks in order in Google Colab (`requirements-notebooks.txt` lists the packages) with the five raw Transfermarkt CSV files alongside.

## Repository contents
| File | Purpose |
|---|---|
| `football_01_data_prep.ipynb` | Builds the player-season dataset |
| `football_02_value_model.ipynb` | Market value model and SQL analysis |
| `app.py`, `scouting.py` | Streamlit dashboard and scoring logic |
| `player_seasons_scored.csv.gz`, `value_history.csv.gz` | Processed data used by the app |
| `requirements.txt`, `requirements-notebooks.txt` | Dependencies for the app and for the notebooks |

## Tools
Python, pandas, scikit-learn, SQL (SQLite), Plotly, Streamlit
