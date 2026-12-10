"""Data and scoring logic for the scouting dashboard (kept separate from the Streamlit code)."""
import sqlite3
import numpy as np
import pandas as pd

DEFAULT_WEIGHTS = {"goals_p90": 40, "assists_p90": 30, "availability": 20, "discipline": 10}
PCT_COLUMNS = {"goals_p90": "pct_goals_p90", "assists_p90": "pct_assists_p90",
               "availability": "pct_availability", "discipline": "pct_discipline"}


def load_data(scored_path="player_seasons_scored.csv.gz", history_path="value_history.csv.gz"):
    players = pd.read_csv(scored_path, parse_dates=["contract_expiration_date"])
    history = pd.read_csv(history_path, parse_dates=["date"])
    return players, history


def make_db(players):
    """Copy the player-season table into an in-memory SQLite database."""
    con = sqlite3.connect(":memory:", check_same_thread=False)
    table = players.copy()
    table["contract_expiration_date"] = table["contract_expiration_date"].dt.strftime("%Y-%m-%d")
    table.to_sql("player_seasons", con, index=False)
    return con


def query_players(con, season, leagues, position, sub_positions, min_minutes, age_min, age_max):
    """Filter players with SQL (parameterised, so user input never goes into the query text)."""
    league_marks = ",".join("?" * len(leagues))
    sub_marks = ",".join("?" * len(sub_positions))
    sql = f"""
        SELECT *
        FROM player_seasons
        WHERE season = ?
          AND position = ?
          AND minutes >= ?
          AND age BETWEEN ? AND ?
          AND league IN ({league_marks})
          AND sub_position IN ({sub_marks})
    """
    params = [season, position, min_minutes, age_min, age_max, *leagues, *sub_positions]
    df = pd.read_sql_query(sql, con, params=params)
    df["contract_expiration_date"] = pd.to_datetime(df["contract_expiration_date"])
    return df


def add_scores(df, weights):
    """Percentile-rank each metric within sub-position, then combine with the chosen weights (0-100)."""
    df = df.copy()
    if df.empty:
        return df.assign(score=pd.Series(dtype=float))
    grouped = df.groupby("sub_position")
    df["pct_goals_p90"] = grouped["goals_p90"].rank(pct=True)
    df["pct_assists_p90"] = grouped["assists_p90"].rank(pct=True)
    df["pct_availability"] = grouped["availability"].rank(pct=True)
    df["pct_discipline"] = 1 - grouped["cards_p90"].rank(pct=True)   # fewer cards = better
    total = sum(weights.values())
    if total == 0:
        df["score"] = 0.0
    else:
        df["score"] = sum(weights[k] * df[PCT_COLUMNS[k]] for k in weights) / total * 100
    return df


def undervalued(df, min_score, min_ratio, sort_by="value_ratio"):
    """Players whose output is strong but whose market value is below the model's estimate."""
    out = df[df["value_ratio"].notna() & (df["score"] >= min_score) & (df["value_ratio"] >= min_ratio)]
    return out.sort_values(sort_by, ascending=False)


def millions(series):
    return series / 1e6
