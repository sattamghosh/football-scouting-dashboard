# Football Player Performance & Scouting Dashboard

**Live app:** [add your Streamlit link here]

A scouting tool that answers one question: *if a club wants to sign a midfielder, which players offer the best value based on what they actually did on the pitch?* It ranks players, compares them side by side, and flags players whose market value is below what a model expects for their output, age and club level.

![Dashboard screenshot](dashboard.png)

## What it does
| Component | What it does |
|---|---|
| Player ranking | Scores players from goals/90, assists/90, availability and discipline, with adjustable weights |
| Player comparison | Radar chart, stat table and market value history for any selected players |
| Performance analysis | Per-90 production and availability for every player-season over the last 10 seasons |
| Scouting intelligence | Value model that flags players valued below the model's estimate, with score, age and ratio filters |
| Dashboard | Interactive Streamlit app (Plotly charts, SQL-backed filters) |

## Data
- Transfermarkt data compiled on Kaggle ("Football Data from Transfermarkt"): appearances, players, clubs, competitions and market valuations.
- Scope: first-tier domestic league matches from 2016/17 to 2025/26 across 14 leagues, giving 69,282 player-season rows (the Big 5 leagues are the app's default).
- Raw files are not in this repository because they are large. `player_seasons_scored.csv.gz` and `value_history.csv.gz` are the processed outputs of the two notebooks.

## How it works
1. **`football_01_data_prep.ipynb`** builds one row per player, season, league and club: minutes, goals, assists, cards, per-90 rates, availability (share of team minutes) and market value at the start and end of the season. Seasons run July to June, with a fix for COVID-delayed 2019/20 matches. Nothing is discarded; players under 900 minutes are flagged, not removed.
2. **`football_02_value_model.ipynb`** fits a ridge regression of log market value on age, league, sub-position, output, minutes and the average value of the player's club mates. Predictions are out-of-sample (cross-validation grouped by player). Output: R² of about 0.88, with estimates typically within a factor of 1.5 of the actual value. The notebook also runs the SQL analysis.
3. **`app.py`** loads the scored table, filters it with SQL (SQLite), scores players with user-chosen weights, and draws the charts.

## Scouting logic
A player is flagged when the weighted score is high (default 60 or more, as a percentile among players in the same sub-position) **and** market value is at least 1.25x below the model's value, within a chosen age limit.

## Limitations
- The data has goals, assists, minutes, cards and market value only. There are no tackles, passes, pressures or xG, so the tool suits attacking and central midfielders best and says little about defensive quality.
- Market value is Transfermarkt's estimate, not a transfer fee.
- Club level drives market value strongly, so a flagged player may simply play for a smaller club. A flag is a reason to watch video, not to sign someone.
- Contract expiry dates reflect the data snapshot and apply to the latest season only.

## Run it yourself
```
pip install -r requirements.txt
streamlit run app.py
```
To rebuild the data, run the two notebooks in order in Colab (`pip install -r requirements-notebooks.txt` locally) with the five raw Transfermarkt CSV files alongside.

## Tools
Python, pandas, scikit-learn, SQL (SQLite), Plotly, Streamlit
