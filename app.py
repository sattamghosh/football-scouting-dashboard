import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from scouting import DEFAULT_WEIGHTS, add_scores, build_reference, load_data, make_db, query_players, undervalued

st.set_page_config(page_title="Football Scouting Dashboard", layout="wide")

BIG5 = ["Premier League (ENG)", "LaLiga (ESP)", "Serie A (ITA)", "Bundesliga (GER)", "Ligue 1 (FRA)"]


@st.cache_data
def get_data():
    return load_data()


@st.cache_resource
def get_db():
    players_df, _ = get_data()
    return make_db(players_df)


@st.cache_data
def get_reference():
    players_df, _ = get_data()
    return build_reference(players_df)


players, history = get_data()
con = get_db()
reference = get_reference()

# ---------------------------------------------------------------- sidebar
st.sidebar.header("Filters")
seasons = sorted(players["season"].unique(), reverse=True)
season_labels = players.drop_duplicates("season").set_index("season")["season_label"].to_dict()
season = st.sidebar.selectbox("Season", seasons, format_func=lambda s: season_labels[s])

all_leagues = sorted(players["league"].unique())
leagues = st.sidebar.multiselect("Leagues", all_leagues, default=[l for l in BIG5 if l in all_leagues])

position = st.sidebar.selectbox("Position group", ["Midfield", "Attack", "Defender"])
sub_options = sorted(players.loc[players["position"] == position, "sub_position"].dropna().unique())
sub_positions = st.sidebar.multiselect("Sub-position", sub_options, default=sub_options)

min_minutes = st.sidebar.slider("Minimum minutes played", 0, 3400, 900, step=100)
age_min, age_max = st.sidebar.slider("Age", 16, 42, (17, 35))
budget = st.sidebar.slider("Maximum market value (EUR m)", 1, 200, 200,
                           help="Set below 200 to see only players you could afford. Players without a market value are hidden.")

st.sidebar.header("Score weights")
st.sidebar.caption("Each metric is ranked against all players with 900+ minutes in the same season and sub-position, then combined with these weights.")
weights = {
    "goals_p90": st.sidebar.slider("Goals per 90", 0, 100, DEFAULT_WEIGHTS["goals_p90"]),
    "assists_p90": st.sidebar.slider("Assists per 90", 0, 100, DEFAULT_WEIGHTS["assists_p90"]),
    "availability": st.sidebar.slider("Availability (share of team minutes)", 0, 100, DEFAULT_WEIGHTS["availability"]),
    "discipline": st.sidebar.slider("Discipline (fewer cards)", 0, 100, DEFAULT_WEIGHTS["discipline"]),
}

if not leagues or not sub_positions:
    st.warning("Choose at least one league and one sub-position.")
    st.stop()

pool = query_players(con, season, leagues, position, sub_positions, min_minutes, age_min, age_max)
if pool.empty:
    st.warning("No players match these filters. Try lowering the minimum minutes or widening the age range.")
    st.stop()
scored = add_scores(pool, weights, reference)

if season == players["season"].max():
    contract = st.sidebar.selectbox("Contract expires by", ["Any", 2027, 2028])
    if contract != "Any":
        scored = scored[scored["contract_expiration_date"].dt.year <= contract]
        if scored.empty:
            st.warning("No players with a contract ending by that year.")
            st.stop()

scored = scored.assign(
    value_m=scored["value_end"] / 1e6,
    fair_value_m=scored["pred_value"] / 1e6,
    label=scored["name"] + " (" + scored["club"] + ")",
)
if budget < 200:
    scored = scored[scored["value_m"] <= budget]
    if scored.empty:
        st.warning("No players at or under that market value. Raise the budget or loosen the other filters.")
        st.stop()

# ---------------------------------------------------------------- header
st.title("Football Player Performance & Scouting Dashboard")
st.caption(
    "Which players offer the best value? Output is measured from goals, assists, minutes and cards in domestic "
    "league games (Transfermarkt data). It does not capture defensive or passing quality, so treat results as a "
    "shortlist to investigate, not a verdict."
)
c1, c2, c3 = st.columns(3)
c1.metric("Players matching filters", len(scored))
c2.metric("Season", season_labels[season])
c3.metric("Median market value (EUR m)", f"{scored['value_m'].median():.1f}")


def display(frame):
    out = pd.DataFrame({
        "Player": frame["name"], "Club": frame["club"], "League": frame["league"],
        "Position": frame["sub_position"], "Age": frame["age"].round(1), "Minutes": frame["minutes"],
        "Goals/90": frame["goals_p90"].round(2), "Assists/90": frame["assists_p90"].round(2),
        "Availability": (frame["availability"] * 100).round(0), "Score": frame["score"].round(1),
        "Value (EUR m)": frame["value_m"].round(2), "Model value (EUR m)": frame["fair_value_m"].round(2),
    })
    return out


tab_rank, tab_value, tab_compare = st.tabs(["Ranking", "Undervalued players", "Compare players"])

# ---------------------------------------------------------------- ranking
with tab_rank:
    top_n = st.slider("Players to show", 10, 50, 20)
    top = scored.sort_values("score", ascending=False).head(top_n)
    st.dataframe(display(top), hide_index=True)
    fig = px.bar(top.head(15).iloc[::-1], x="score", y="label", orientation="h",
                 labels={"score": "Score (0-100)", "label": ""}, title="Top 15 by score")
    st.plotly_chart(fig)

# ---------------------------------------------------------------- undervalued
with tab_value:
    st.write("A player is flagged when the score is high **and** the market value is below what the model "
             "expects for a player of that age, league, club level, position and output.")
    v1, v2, v3, v4 = st.columns(4)
    min_score = v1.slider("Minimum score", 0, 100, 60)
    min_ratio = v2.slider("Model value / market value at least", 1.0, 3.0, 1.25, step=0.05)
    max_age = v3.slider("Maximum age", 17, 40, 30)
    sort_label = v4.selectbox("Sort by", ["Value ratio", "Value gap (EUR)"])
    sort_col = "value_ratio" if sort_label == "Value ratio" else "value_gap"

    candidates = undervalued(scored[scored["age"] <= max_age], min_score, min_ratio, sort_col)
    st.write(f"**{len(candidates)} players flagged**")
    if len(candidates):
        table = display(candidates.head(30))
        table["Value ratio"] = candidates.head(30)["value_ratio"].round(2).values
        st.dataframe(table, hide_index=True)

    base = scored[scored["value_ratio"].notna() & (scored["value_m"] > 0)]
    if len(base):
        fig = px.scatter(base, x="fair_value_m", y="value_m", hover_name="label", opacity=0.45,
                         hover_data={"age": True, "score": ":.1f", "fair_value_m": ":.1f", "value_m": ":.1f"},
                         log_x=True, log_y=True,
                         labels={"fair_value_m": "Model value (EUR m)", "value_m": "Market value (EUR m)"},
                         title="Market value vs model value (points below the line are valued under the model)")
        lo, hi = base[["fair_value_m", "value_m"]].min().min(), base[["fair_value_m", "value_m"]].max().max()
        fig.add_trace(go.Scatter(x=[lo, hi], y=[lo, hi], mode="lines", name="Equal value",
                                 line=dict(dash="dash", color="grey")))
        if len(candidates):
            fig.add_trace(go.Scatter(x=candidates["fair_value_m"], y=candidates["value_m"], mode="markers",
                                     name="Flagged", text=candidates["label"],
                                     marker=dict(color="red", size=9)))
        st.plotly_chart(fig)

# ---------------------------------------------------------------- compare
with tab_compare:
    options = scored.sort_values("score", ascending=False)["label"].tolist()
    chosen = st.multiselect("Choose players to compare", options, default=options[:3])
    picked = scored[scored["label"].isin(chosen)]
    if picked.empty:
        st.info("Pick at least one player.")
    else:
        categories = ["Goals/90", "Assists/90", "Availability", "Discipline"]
        radar = go.Figure()
        for _, row in picked.iterrows():
            values = [row["pct_goals_p90"], row["pct_assists_p90"], row["pct_availability"], row["pct_discipline"]]
            values = [v * 100 for v in values]
            radar.add_trace(go.Scatterpolar(r=values + values[:1], theta=categories + categories[:1],
                                            fill="toself", name=row["label"]))
        radar.update_layout(polar=dict(radialaxis=dict(range=[0, 100])),
                            title="Percentile rank within sub-position (100 = best)")
        st.plotly_chart(radar)
        st.dataframe(display(picked), hide_index=True)

        hist = history[history["player_id"].isin(picked["player_id"])].merge(
            picked[["player_id", "label"]].drop_duplicates("player_id"), on="player_id")
        if not hist.empty:
            hist = hist.assign(value_m=hist["market_value_in_eur"] / 1e6)
            line = px.line(hist, x="date", y="value_m", color="label",
                           labels={"value_m": "Market value (EUR m)", "date": "", "label": ""},
                           title="Market value over time")
            st.plotly_chart(line)

with st.expander("How the scores and values work"):
    st.markdown(
        "- **Score**: goals/90, assists/90, availability and discipline are each converted to a percentile against "
        "all players with 900+ minutes in the same season and sub-position (all leagues), then combined with your weights.\n"
        "- **Model value**: a regression on market value at the end of each season (age, league, sub-position, "
        "output, minutes and the average value of the player's club mates). Predictions are out-of-sample.\n"
        "- **Limits**: no tackles, passing or xG data; market value is Transfermarkt's estimate, not a transfer fee; "
        "club level is a strong driver of value, so a flagged player may simply play for a smaller club."
    )
