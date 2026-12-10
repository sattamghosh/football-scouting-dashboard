"""Data and scoring logic for the scouting dashboard."""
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
    params = [int(season), position, int(min_minutes), float(age_min), float(age_max), *leagues, *sub_positions]
    df = pd.read_sql_query(sql, con, params=params)
    df["contract_expiration_date"] = pd.to_datetime(df["contract_expiration_date"])
    return df


def build_reference(players):
    """Reference distributions: all qualified (900+ minutes) outfield players of the same season and sub-position,
    across every league. Scores are measured against these, so they do not depend on the current filters and are
    never based on a tiny group (a filter that leaves two left midfielders would otherwise rank both near the top)."""
    ref = players[players["qualified"] & (players["position"] != "Goalkeeper")]
    out = {}
    for (season, sub), g in ref.groupby(["season", "sub_position"]):
        out[(season, sub)] = {
            "goals_p90": np.sort(g["goals_p90"].to_numpy()),
            "assists_p90": np.sort(g["assists_p90"].to_numpy()),
            "availability": np.sort(g["availability"].to_numpy()),
            "cards_p90": np.sort(g["cards_p90"].to_numpy()),
        }
    return out


def _percentile(sorted_values, x):
    """Mid-rank percentile of x within a sorted array (0 to 1)."""
    n = len(sorted_values)
    return (np.searchsorted(sorted_values, x, side="left") + np.searchsorted(sorted_values, x, side="right")) / (2 * n)


def add_scores(df, weights, reference):
    """Percentile of each metric against the reference group, combined with the chosen weights (0-100)."""
    df = df.copy()
    if df.empty:
        return df.assign(score=pd.Series(dtype=float))
    for col in ["pct_goals_p90", "pct_assists_p90", "pct_availability", "pct_discipline"]:
        df[col] = 0.5
    for (season, sub), idx in df.groupby(["season", "sub_position"]).groups.items():
        ref = reference.get((season, sub))
        if ref is None:
            continue
        rows = df.loc[idx]
        df.loc[idx, "pct_goals_p90"] = _percentile(ref["goals_p90"], rows["goals_p90"].to_numpy())
        df.loc[idx, "pct_assists_p90"] = _percentile(ref["assists_p90"], rows["assists_p90"].to_numpy())
        df.loc[idx, "pct_availability"] = _percentile(ref["availability"], rows["availability"].to_numpy())
        df.loc[idx, "pct_discipline"] = 1 - _percentile(ref["cards_p90"], rows["cards_p90"].to_numpy())   # fewer cards = better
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
