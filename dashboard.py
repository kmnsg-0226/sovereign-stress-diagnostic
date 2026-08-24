"""Sovereign stress & financial conditions dashboard (Streamlit).

Presentation layer only. Reads processed artefacts written by update_live.py.
No score, threshold, classification or rule is computed or altered here.

Launch:  python3 -m streamlit run dashboard.py
"""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

DASH = Path(__file__).parent / "data/dashboard"
PROC = Path(__file__).parent / "data/processed"
st.set_page_config(page_title="Sovereign Stress Monitor", layout="wide")
pio.templates["institutional"] = go.layout.Template(layout=go.Layout(
    font=dict(family="Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, sans-serif",
              size=12, color="#1d2733"), paper_bgcolor="#f7f8fa", plot_bgcolor="#ffffff",
    colorway=["#1f4e79", "#b7791f", "#9d3f3f", "#3d7a67", "#687483"],
    margin=dict(l=36, r=28, t=24, b=36),
    xaxis=dict(showgrid=False, showline=True, linecolor="#c9d0d8", zeroline=False),
    yaxis=dict(gridcolor="#e7ebef", gridwidth=1, showline=False, zeroline=False),
    legend=dict(orientation="h", y=-0.18, x=0, bgcolor="rgba(0,0,0,0)")
))
pio.templates.default = "institutional"
st.markdown("""<style>
  .block-container { max-width: 1440px; padding-top: 1.25rem; padding-bottom: 3rem; }
  h1, h2, h3 { color: #17212b; letter-spacing: -0.025em; }
  h1 { font-size: 1.8rem !important; font-weight: 650 !important; margin-bottom: .1rem !important; }
  h2 { font-size: 1.25rem !important; font-weight: 650 !important; margin-top: 2.2rem !important; }
  h3 { font-size: 1rem !important; font-weight: 650 !important; margin-top: 1.7rem !important; }
  [data-testid="stCaptionContainer"] { color: #687483; font-size: .78rem; line-height: 1.45; }
  [data-testid="stMetric"] { background: transparent; border: 0; border-top: 1px solid #e0e3e7; border-radius: 0; padding: .65rem 0; min-height: 0; }
  [data-testid="stMetricLabel"] { color: #687483; font-size: .72rem; font-weight: 650; letter-spacing: .045em; text-transform: uppercase; }
  [data-testid="stMetricValue"] { color: #17212b; font-size: 1.55rem; font-weight: 650; }
  [data-testid="stDataFrame"] { border: 1px solid #e0e3e7; border-radius: 0; overflow: hidden; }
  [data-testid="stAlert"] { background:#f5f6f7 !important; color:#4f5d6b !important; border-radius:0; border:0; border-left:2px solid #aeb8c3; padding:.55rem .75rem; }
  [data-testid="stSidebar"] { border-right: 1px solid #d9e0e7; }
  [data-testid="stSidebar"] [data-testid="stCaptionContainer"] { font-size: .7rem; }
  [data-testid="stSidebar"] h3 { font-size: .78rem !important; text-transform: uppercase; letter-spacing: .06em; color: #687483; }
  [data-testid="stExpander"] { border-color: #e0e3e7; border-radius: 0; }
  [data-testid="stHorizontalBlock"] { gap: .9rem; }
  [data-testid="stPlotlyChart"] { border: 0; border-radius: 0; background: transparent; padding: 0; }
  .modebar { display:none !important; }
  .stale-note { border-left:2px solid #aeb8c3; padding:.35rem .65rem; margin:.25rem 0; color:#4f5d6b; font-size:.78rem; background:#f5f6f7; }
  .research-kicker { color:#687483; font-size:.69rem; font-weight:700; letter-spacing:.09em; text-transform:uppercase; margin:1.4rem 0 .45rem; }
  .research-sheet { border-top:1px solid #e0e3e7; border-bottom:1px solid #e0e3e7; margin:.8rem 0 1.5rem; }
  .research-state { display:grid; grid-template-columns:1.35fr 1fr 1fr; gap:1.5rem; padding:.75rem 0; }
  .research-state > div + div { border-left:1px solid #e0e3e7; padding-left:1.5rem; }
  .research-label { color:#687483; font-size:.68rem; font-weight:700; letter-spacing:.075em; text-transform:uppercase; margin-bottom:.35rem; }
  .research-number { color:#17212b; font-size:3.25rem; font-weight:650; letter-spacing:-.06em; line-height:1; font-variant-numeric:tabular-nums; }
  .research-value { color:#17212b; font-size:1.05rem; font-weight:650; line-height:1.25; }
  .research-muted { color:#687483; font-size:.76rem; line-height:1.45; margin-top:.35rem; }
  .research-band { display:grid; grid-template-columns:repeat(4,1fr); border-top:1px solid #e0e3e7; }
  .research-band div { padding:.7rem 0; }
  .research-band div + div { border-left:1px solid #e0e3e7; padding-left:1rem; }
  .research-ledger { border-top:1px solid #e0e3e7; margin-top:.7rem; }
  .research-ledger-row { display:grid; grid-template-columns:1.15fr 1.4fr 1fr 1fr; gap:.75rem; padding:.55rem 0; border-bottom:1px solid #e0e3e7; font-size:.74rem; }
  .research-ledger-title { font-weight:650; color:#17212b; } .research-ledger-score { color:#1f4e79; font-variant-numeric:tabular-nums; font-weight:650; }
  .research-ledger-note { color:#687483; } .research-ledger-note b { color:#17212b; font-weight:600; }
  .research-takeaway { border-left:2px solid #1f4e79; padding:.25rem 0 .25rem .75rem; margin:.25rem 0 .8rem; color:#3d4a57; font-size:.84rem; line-height:1.45; }
  .research-token { display:inline-block; color:#4f5d6b; margin:0 .35rem .2rem 0; padding-left:.55rem; border-left:1px solid #c9d0d8; line-height:1.25; }
  .research-summary { display:flex; gap:1.2rem; flex-wrap:wrap; padding:.6rem 0; border-top:1px solid #e0e3e7; border-bottom:1px solid #e0e3e7; color:#687483; font-size:.74rem; }
  .research-summary b { color:#17212b; font-weight:650; font-variant-numeric:tabular-nums; }
  .research-diagnostic { border-top:1px solid #e0e3e7; padding:.7rem 0; color:#3d4a57; font-size:.82rem; line-height:1.45; }
  .research-diagnostic b { color:#17212b; font-weight:700; }
  .research-hypothesis { padding:.7rem 0 .8rem; border-bottom:1px solid #e0e3e7; }
  .research-hypothesis-head { color:#17212b; font-size:.9rem; font-weight:650; } .research-hypothesis-score { color:#1f4e79; margin-left:.45rem; font-variant-numeric:tabular-nums; }
  .research-evidence-line { color:#687483; font-size:.74rem; margin:.35rem 0 0; } .research-evidence-line b { color:#4f5d6b; font-size:.66rem; letter-spacing:.06em; }
  .monitor-state { color:#b7682d; font-size:clamp(1rem, 1.65vw, 1.55rem); font-weight:650; line-height:1.15; white-space:nowrap; }
  @media (max-width: 640px) {
    .block-container { padding: 1.3rem 1rem 2rem; }
    h1 { font-size: 1.75rem !important; }
    [data-testid="stHorizontalBlock"] { flex-direction: column; }
    [data-testid="column"] { width: 100% !important; min-width: 100% !important; }
    .research-state, .research-band, .research-ledger-row { grid-template-columns:1fr; gap:.55rem; }
    .research-state > div + div, .research-band div + div { border-left:0; padding-left:0; border-top:1px solid #e0e3e7; padding-top:.65rem; }
    .research-number { font-size:2.2rem; }
  }
</style>""", unsafe_allow_html=True)

HELP = {
    "core": "Core Comparable Sovereign Stress — equal-weight mean of the three channels every "
            "country has (Rates, FX/Hard-asset, Financial transmission). Use this for "
            "cross-country comparison.",
    "ext": "Extended Diagnostic — mean of ALL channels available for that country. The US has "
           "5 (adds Funding and Liquidity); every other country has 4. Because the channel "
           "count differs, this score is NOT comparable across countries.",
    "struct": "Structural Vulnerability — IMF debt/GDP and deficit/GDP, equal-weighted and "
              "min-max scaled across the six countries. Highly weight-sensitive: read the range.",
    "fc": "Financial Conditions — 0 = very easy, 50 = neutral, 100 = very tight. A FALLING "
          "score means easing.",
    "monitor": "Monitor State — rules-based count of sovereign-stress channels currently firing.",
    "mech": "Economic Mechanism Label — the event-study classification of what KIND of shock an "
            "episode was. Answers a different question from Monitor State; they are not "
            "expected to match mechanically.",
}
FRESH_ICON = {"CURRENT": "🟢", "DELAYED": "🟡", "STALE": "🔴"}
# semantic palette: green easing/benign · amber watch/elevated · red severe · gray stale/pending
GREEN, AMBER, RED, GRAY, BLUE = "#2a9d8f", "#e9c46a", "#e76f51", "#9aa0a6", "#4c78a8"
BANDS = [(0, 40, "benign / easy", "rgba(42,157,143,.10)"),
         (40, 60, "neutral / watch", "rgba(233,196,106,.13)"),
         (60, 80, "elevated", "rgba(231,111,81,.12)"),
         (80, 100, "severe", "rgba(231,111,81,.24)")]


def _add_bands(fig, horizontal=True):
    for _, threshold, label, _ in BANDS[:-1]:
        if horizontal:
            fig.add_vline(x=threshold, line_dash="dot", line_color="#c9d0d8", line_width=1)
        else:
            fig.add_hline(y=threshold, line_dash="dot", line_color="#c9d0d8", line_width=1)
    return fig


def _band_color(v):
    return GREEN if v < 40 else AMBER if v < 60 else RED if v < 80 else "#c1121f"


def _support(v):
    return "STRONG" if v >= 65 else "MODERATE" if v >= 35 else "WEAK"


def _latest_marker(fig, x, y, label, color, position="middle right"):
    fig.add_scatter(x=[x], y=[y], mode="markers+text", text=[f"{label} {y:.1f}"],
                    textposition=position, textfont=dict(size=10, color="#4f5d6b"),
                    marker=dict(size=8, color="#ffffff", line=dict(color=color, width=2)),
                    showlegend=False, hovertemplate=f"{label}: {y:.1f}<extra></extra>")


def _tail(df, years):
    """pandas 3.0 removed DataFrame.last()."""
    return df[df.index >= df.index.max() - pd.DateOffset(years=years)]


@st.cache_data(ttl=60)
def load():
    j = json.loads((DASH / "us_live_state.json").read_text())
    cs = pd.read_csv(DASH / "current_country_states.csv", index_col=0)
    fc = pd.read_parquet(DASH / "financial_conditions_history.parquet")
    bt = pd.read_parquet(DASH / "btc_regime_history.parquet")
    pe = pd.read_csv(DASH / "policy_events.csv")
    fr = pd.read_csv(DASH / "data_freshness.csv")
    w = pd.read_csv(DASH / "policy_event_us_2026_windows.csv", index_col=0)
    rc = pd.read_csv(DASH / "root_cause_current.csv", index_col="country")
    rh = pd.read_parquet(DASH / "root_cause_history.parquet")
    gd = pd.read_parquet(DASH / "global_local_decomposition.parquet")
    return j, cs, fc, bt, pe, fr, w, rc, rh, gd


try:
    J, CS, FC, BT, PE, FR, W, RC, RH, GD = load()
except Exception as e:
    st.error(f"Dashboard artefacts missing — run `python3 update_live.py` first.\n\n{e}")
    st.stop()

PAGES = ["1 · Global Sovereign Monitor", "2 · US Live Monitor",
         "3 · Financial Conditions & Policy", "4 · Bitcoin / Gold / Liquidity",
         "5 · Historical Episodes", "6 · Root-Cause Diagnosis"]
page = st.sidebar.radio("Page", PAGES)
st.sidebar.caption(f"confirmed through {J['confirmed_through']} · live through {J['live_through']}")
st.sidebar.caption(f"generated {J['generated_utc']}")

# ----------------------------------------------------------------- page 1
if page == PAGES[0]:
    st.title("Global sovereign monitor")
    st.caption("Sovereign stress is frozen from Stages 5–6. Financial conditions are a "
               "separate layer (US only).")
    with st.expander("Score definitions", expanded=False):
        st.caption("Core Comparable uses the three shared channels and is cross-country comparable. "
                   "Extended Diagnostic averages all available channels and is not comparable across countries.")
    tbl = CS.copy()
    tbl["freshness"] = tbl["freshness_status"].map(lambda s: f"{FRESH_ICON[s]} {s}")
    tbl["structural"] = tbl.apply(
        lambda r: f"{r['structural_bucket']} "
                  f"({r['structural_range_low']:.0f}–{r['structural_range_high']:.0f})", axis=1)
    show = tbl[["core_comparable_stress", "extended_diagnostic", "n_channels_used",
                "channels_fired", "monitor_state", "structural", "asof", "days_stale", "freshness"]]
    show.columns = ["Core comparable", "Extended (not comparable)", "channels used",
                    "channels fired", "monitor_state", "Structural (range)",
                    "as_of_date", "days_stale", "freshness_status"]
    st.subheader("Latest confirmed market stress")
    st.caption("Values use each country's latest **confirmed** inputs. Countries marked STALE "
               "are not live.")
    st.dataframe(show, width="stretch")
    stale = CS[CS["freshness_status"] != "CURRENT"]
    for c, r in stale.iterrows():
        # NOTE: use explicit r["asof"] — attribute access r.asof resolves to pandas'
        # Series.asof METHOD, which rendered as a bound-method repr instead of the date.
        st.markdown(f"<div class='stale-note'><b>{c} · {r['freshness_status']}</b> · latest confirmed inputs through {r['asof']} ({int(r['days_stale'])} days old)</div>", unsafe_allow_html=True)
    fig = px.scatter(CS.reset_index(), x="core_comparable_stress", y="structural_0_100",
                     text="country", height=460,
                     labels={"core_comparable_stress": "Core comparable sovereign stress (0–100)",
                             "structural_0_100": "Structural vulnerability (central estimate)"})
    fig.update_traces(textposition="top center", marker=dict(size=16),
                      customdata=CS[["structural_range_low", "structural_range_high", "structural_bucket"]].values,
                      hovertemplate="%{text}<br>Core stress: %{x:.1f}<br>Structural central: %{y:.1f}<br>Weight-sensitivity range: %{customdata[0]:.0f}–%{customdata[1]:.0f} (%{customdata[2]})<extra></extra>")
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.caption("Core Comparable Stress is primary. Structural Vulnerability is shown as a central estimate; its weight-sensitivity range (not a confidence interval) is available on hover and in the table.")

    hm = pd.DataFrame({
        "Core stress": CS["core_comparable_stress"],
        "Structural": CS["structural_0_100"],
        "Range width": CS["structural_range_high"] - CS["structural_range_low"],
        "Channels fired": CS["channels_fired"],
        "Days stale": CS["days_stale"]})
    flat_status = {"CURRENT": "#3d7a67", "DELAYED": "#9aa0a6", "STALE": "#c1121f"}
    ylab = [f"<span style='color:{flat_status[CS.loc[i, 'freshness_status']]};'>●</span> {i}" for i in hm.index]
    znorm = hm.apply(lambda c: (c - c.min()) / (c.max() - c.min()) if c.max() > c.min() else c * 0)
    fig_h = go.Figure(go.Heatmap(
        z=znorm.values, x=list(hm.columns), y=ylab,
        text=hm.round(0).astype(int).values, texttemplate="%{text}", textfont=dict(size=13),
        colorscale=[[0, "#e8f2f1"], [0.5, AMBER], [1, RED]], showscale=False,
        hovertemplate="%{y} · %{x}: %{text}<extra></extra>"))
    fig_h.update_layout(height=330, xaxis=dict(side="top", tickangle=0), margin=dict(l=10, r=10, t=60, b=10))
    with st.expander("Cross-country overview", expanded=False):
        st.plotly_chart(fig_h, width="stretch")
        st.caption("Colour is normalised **within each column** (darker = higher for that metric), "
                   "so columns are not on a shared scale. Structural range width reflects "
                   "sensitivity to weighting choices. Extended Diagnostic is deliberately excluded "
                   "— it is not cross-country comparable. A red dot marks stale inputs.")

# ----------------------------------------------------------------- page 2
elif page == PAGES[1]:
    st.title("US live monitor")
    s, f, b, sc = J["sovereign"], J["financial_conditions"], J["btc"], J["structural"]
    st.caption("Confirmed sovereign state with a separately dated live financial-conditions overlay.")

    st.subheader(f"LATEST CONFIRMED SOVEREIGN STATE — as of "
                 f"{s.get('asof', J['confirmed_through'])}")
    st.caption("Sovereign stress uses **confirmed** official inputs. Financial conditions "
               f"below carry a separate **live** layer through {J['live_through']}.")
    c = st.columns(4)
    with c[0]:
        st.markdown("**Structural vulnerability**")
        st.markdown(f"### {sc['bucket']}")
        st.caption(f"central {sc['combined']:.0f} · range {sc['range_low']:.0f}–"
                   f"{sc['range_high']:.0f} · highly weight-sensitive", help=HELP["struct"])
    with c[1]:
        st.markdown("**Sovereign stress (monitor state)**")
        st.markdown(f"<div class='monitor-state'>{s['monitor_state']}</div>", unsafe_allow_html=True)
        st.caption(f"{s['channels_fired']}/5 channels fired", help=HELP["monitor"])
    with c[2]:
        st.markdown("**Core comparable stress**")
        st.markdown(f"### {s['core_comparable_0_100']:.1f} / 100")
        st.caption(f"3 comparable channels", help=HELP["core"])
    with c[3]:
        st.markdown("**Extended US diagnostic**")
        st.markdown(f"### {s['extended_diagnostic_0_100']:.1f} / 100")
        st.caption(f"{s['n_channels_used']} channels — not cross-country comparable",
                   help=HELP["ext"])
    st.caption("Both stress scores are shown because they differ: the extended score includes "
               "US-only Funding and Liquidity channels that pull the average down.")

    st.subheader("Financial conditions")
    st.caption("0 = very easy · 50 = neutral · 100 = very tight. A **falling** score is easing.",
               help=HELP["fc"])
    chg = J["fc_change_confirmed_to_live"]
    cc = st.columns(3)
    cc[0].metric(f"CONFIRMED (official through {J['confirmed_through']})",
                 f"{f['confirmed_score']:.1f}", f['confirmed_direction'])
    cc[1].metric(f"LIVE (through {J['live_through']})", f"{f['live_score']:.1f}",
                 f"{chg:+.1f} → {f['live_direction']}", delta_color="inverse")
    cc[2].markdown(f"**{f['confirmed_score']:.1f} → {f['live_score']:.1f}**"
                   f"  ({chg:+.1f}, {f['live_direction'].lower()})")
    sub = pd.Series(f["subchannels_live"]).sort_values()
    figs = px.bar(x=sub.values, y=sub.index, orientation="h", range_x=[0, 100], height=320,
                  text=[f"{v:.0f}" for v in sub.values],
                  labels={"x": "0 easy → 100 tight", "y": ""})
    figs.update_traces(textposition="outside")
    figs.update_layout(showlegend=False)
    st.plotly_chart(figs, width="stretch")

    st.subheader("What moved: confirmed → live financial conditions")
    conf, liv = f["subchannels_confirmed"], f["subchannels_live"]
    figs2 = go.Figure()
    items = [("Overall FC", f["confirmed_score"], f["live_score"], True)] + \
            [(k, conf[k], liv[k], False) for k in conf]
    for name, c0, c1, is_overall in items:
        col = GREEN if c1 < c0 else RED
        figs2.add_scatter(x=["Confirmed", "Live"], y=[c0, c1], mode="lines+markers+text",
                          line=dict(color=col, width=4 if is_overall else 2,
                                    dash="solid" if is_overall else "dot"),
                          marker=dict(size=11 if is_overall else 8, color=col),
                          text=[f"{c0:.1f}", f"{c1:.1f}"],
                          textposition=["middle left", "middle right"],
                          name=f"{name} ({c1-c0:+.1f})",
                          hovertemplate=f"{name}: {c0:.1f} → {c1:.1f} ({c1-c0:+.1f})<extra></extra>")
    figs2.update_layout(height=430, yaxis=dict(title="0 easy → 100 tight", range=[0, 100]),
                        xaxis=dict(title=""), margin=dict(l=70, r=70, t=30, b=30))
    st.plotly_chart(figs2, width="stretch")
    st.caption("**Lower = easier.** Green lines eased, red tightened. Thick solid line is the "
               "overall score. Largest moves: Liquidity and Rates; Credit was the only "
               "channel to tighten.")

    st.subheader("Sovereign channels")
    k = st.columns(3)
    for i, n in enumerate(["RatesStress", "FXHardAssetStress", "FinancialTransmissionStress"]):
        k[i].markdown(f"**{n}**\n\n### {s[n]:.0f} / 100")
    st.markdown(f"<div class='research-takeaway'><b>{J['divergence_text']}.</b> corr(Sovereign stress, Financial conditions) = {J['sov_fc_correlation']} — related, not orthogonal.</div>", unsafe_allow_html=True)

    st.subheader("US sovereign stress and financial conditions over time")
    rng = st.radio("Range", ["3M", "6M", "1Y"], index=1, horizontal=True, key="us_tl")
    months = {"3M": 3, "6M": 6, "1Y": 12}[rng]
    h = FC[FC.index >= FC.index.max() - pd.DateOffset(months=months)]
    conf_end = pd.Timestamp(J["confirmed_through"])
    figt = go.Figure()
    _add_bands(figt, horizontal=False)
    figt.add_scatter(x=h.index, y=h["SovereignStressCore"], name="Sovereign · Core comparable",
                     line=dict(color=RED, width=2.5))
    figt.add_scatter(x=h.index, y=h["SovereignStress"], name="Sovereign · Extended US",
                     line=dict(color=AMBER, width=1.6, dash="dot"))
    hc = h[h.index <= conf_end]
    hl = h[h.index >= conf_end]
    figt.add_scatter(x=hc.index, y=hc["FinancialConditionsScore"], name="Confirmed FC",
                     line=dict(color=BLUE, width=2.5))
    figt.add_scatter(x=hl.index, y=hl["FinancialConditionsScore"], name="Live FC",
                     line=dict(color=BLUE, width=2.5, dash="dash"))
    figt.add_vline(x=pd.Timestamp("2026-08-19"), line_dash="dot", line_color=GRAY)
    figt.add_annotation(x=pd.Timestamp("2026-08-19"), y=1.02, yref="paper",
                        text="2026-08-19 buyback marker", showarrow=False,
                        font=dict(size=10, color=GRAY))
    confirmed_history = h[h.index <= conf_end]
    _latest_marker(figt, confirmed_history.index[-1], confirmed_history["SovereignStressCore"].iloc[-1],
                   "Core", RED, "top left")
    _latest_marker(figt, confirmed_history.index[-1], confirmed_history["FinancialConditionsScore"].iloc[-1],
                   "Confirmed FC", BLUE, "bottom left")
    figt.update_layout(height=460, yaxis=dict(title="0 – 100", range=[0, 100]),
                       xaxis_title="", legend=dict(orientation="h", y=-0.18),
                       margin=dict(l=10, r=105, t=40, b=10))
    st.plotly_chart(figt, width="stretch")
    st.caption("Live FC may extend beyond the confirmed sovereign inputs (dashed segment). "
               "The marker is a date label only — no causal claim is made.")

# ----------------------------------------------------------------- page 3
elif page == PAGES[2]:
    st.title("Financial conditions & policy transmission")
    st.caption("Financial conditions: 0 easy → 100 tight. Falling = easing.")
    d = _tail(FC.dropna(subset=["FinancialConditionsScore"]), 3)
    fig = go.Figure()
    fig.add_scatter(x=d.index, y=d.FinancialConditionsScore, name="Financial conditions (↑ tighter)")
    fig.add_scatter(x=d.index, y=d.SovereignStressCore, name="Core Comparable Sovereign Stress")
    fig.add_hline(y=50, line_dash="dash", opacity=.4, annotation_text="FC neutral")
    fig.add_vline(x=pd.Timestamp("2026-08-19"), line_dash="dot", line_color=GRAY, line_width=1)
    fig.add_annotation(x=pd.Timestamp("2026-08-19"), y=1.01, yref="paper", text="buyback marker",
                       showarrow=False, font=dict(color=GRAY, size=9), yanchor="bottom")
    confirmed_history = d[d.index <= pd.Timestamp(J["confirmed_through"])]
    _latest_marker(fig, confirmed_history.index[-1], confirmed_history["FinancialConditionsScore"].iloc[-1],
                   "Confirmed FC", BLUE, "bottom left")
    _latest_marker(fig, confirmed_history.index[-1], confirmed_history["SovereignStressCore"].iloc[-1],
                   "Core", "#1f4e79", "top left")
    fig.update_layout(height=420, yaxis_title="0–100", margin=dict(r=105),
                      xaxis=dict(range=[d.index.min(), d.index.max() + pd.Timedelta(days=60)]))
    st.plotly_chart(fig, width="stretch")

    st.subheader("Sovereign stress × financial conditions")
    p = _tail(FC.dropna(), 1)
    fig2 = go.Figure()
    fig2.add_scatter(x=p.SovereignStressCore, y=p.FinancialConditionsScore, mode="markers",
                     marker=dict(size=6, color=list(range(len(p))), colorscale=[[0, "#e7eef3"], [0.5, "#8ca4b8"], [1, "#1f4e79"]],
                                 colorbar=dict(title="older → newer")),
                     text=[str(i.date()) for i in p.index], name="")
    fig2.add_scatter(x=[p.SovereignStressCore.iloc[-1]], y=[p.FinancialConditionsScore.iloc[-1]],
                     mode="markers", marker=dict(size=16, color="red"), name="current")
    fig2.add_hline(y=50, line_dash="dash", annotation_text="FC neutral")
    fig2.add_vline(x=60, line_dash="dash", annotation_text="elevated core-stress threshold")
    fig2.update_layout(height=460, xaxis_title="Core Comparable Sovereign Stress (cross-country comparable)",
                       yaxis_title="Financial conditions (↑ tighter)", showlegend=False)
    st.plotly_chart(fig2, width="stretch")
    st.caption("Upper-right = severe broadening stress · lower-right = policy-supported but "
               "unresolved fiscal concern · upper-left = monetary/inflation tightening.")

    st.subheader("Policy events (exogenous labels — never model inputs)")
    with st.expander("Show policy events", expanded=False):
        st.caption("A Treasury buyback is a debt-management operation, not QE.")
        st.dataframe(PE, width="stretch")
    st.subheader("US 2026-08-19 event windows")
    with st.expander("Show event windows", expanded=False):
        st.caption("Baseline = last pre-announcement close (2026-08-18). PENDING windows do not "
                   "yet exist and are filled automatically by update_live.py.")
        st.dataframe(W, width="stretch")

# ----------------------------------------------------------------- page 4
elif page == PAGES[3]:
    st.title("Bitcoin / gold / liquidity diagnostics")
    st.caption("Bitcoin is a downstream response variable. It never enters sovereign stress.")
    b = J["btc"]
    c = st.columns(4)
    c[0].markdown(f"**BTC regime**\n\n### {b['regime']}")
    c[1].metric("BTC 20D", f"{b['ret_20d']:+.1f}%")
    c[2].metric("vs SPY 20D", f"{b['vs_spy_20d']:+.1f}pp")
    c[3].metric("vs gold 20D", f"{b['vs_gold_20d']:+.1f}pp")

    st.subheader("Hard-asset regime — rule checklist")
    st.caption("The frozen rule, condition by condition. The threshold was **not** adjusted to "
               "fit the current observation.")
    for r in b.get("rule_checklist", []):
        st.markdown(f"{'✓' if r['met'] else '✗'} {r['condition']} — `{r['value']}`")
    if b["regime"] == "UNCLASSIFIED":
        st.caption("Result: UNCLASSIFIED — near a hard-asset configuration, but at least one condition is not met.")

    d = _tail(BT.dropna(subset=["corr_spy_60"]), 3)
    fig = go.Figure()
    for k, nm in [("corr_spy_60", "corr(BTC, SPY) 60D"), ("corr_gold_60", "corr(BTC, gold) 60D"),
                  ("corr_dxy_60", "corr(BTC, DXY) 60D"), ("corr_dreal_60", "corr(BTC, Δreal) 60D")]:
        fig.add_scatter(x=d.index, y=d[k], name=nm)
    fig.add_hline(y=0, line_dash="dash", opacity=.4)
    fig.update_layout(height=420, yaxis_title="rolling correlation")
    st.plotly_chart(fig, width="stretch")
    st.caption("If corr(BTC, gold) exceeds corr(BTC, SPY), the configuration is more consistent with a hard-asset reading. Descriptive, not proof.")

# ----------------------------------------------------------------- page 5
elif page == PAGES[4]:
    st.title("Historical episodes")
    st.caption("Peak-state comparisons put the current cross-country monitor in historical context.")
    st.caption("Monitor state and economic mechanism labels answer different questions: Italy 2018 is SOVEREIGN_STRESS on the monitor but UNCLASSIFIED as a mechanism because the ECB aggregate spread moved only 18.1bp.")
    v = PROC / "stage6_validation.csv"
    if v.exists():
        t = pd.read_csv(v, index_col=0)
        t = t.rename(columns={"state": "monitor_state"})
        # Cross-country headline must use the three channels every country has. The US peak
        # averages 5 channels, all others 4, so the extended score is not comparable.
        CORE3 = ["RatesStress", "FXHardAssetStress", "FinancialTransmissionStress"]
        t.insert(0, "CoreComparablePeak", t[CORE3].mean(axis=1).round(1))
        t = t.rename(columns={"OverallMarketStress": "ExtendedDiagnosticPeak (not comparable)"})
        t.index = [f"{i} 2026 — historical peak" if i == "US" else i for i in t.index]
        st.subheader("Historical peak state")
        st.caption("Peak values, not current values. The US row is the 2026-08-17 peak; the "
                   "current US state is on page 2. **CoreComparablePeak** (3 shared channels) "
                   "is the cross-country metric; ExtendedDiagnosticPeak averages a different "
                   "channel count per country and is not comparable.", help=HELP["monitor"])
        with st.expander("Show historical peak detail", expanded=False):
            st.dataframe(t, width="stretch")
    if v.exists():
        st.subheader("Episode comparison by channel")
        ep = t.copy()
        ep.index = [str(i).replace(" 2026 — historical peak", " 2026") for i in ep.index]
        cols = {"RatesStress": "Rates", "FXHardAssetStress": "FX / Hard asset",
                "FinancialTransmissionStress": "Transmission",
                "CoreComparablePeak": "CoreComparablePeak"}
        long = (ep[list(cols)].rename(columns=cols).stack().rename("value")
                .reset_index().rename(columns={"level_0": "episode", "level_1": "channel"}))
        order = ["Rates", "FX / Hard asset", "Transmission", "CoreComparablePeak"]
        figd = go.Figure()
        _add_bands(figd, horizontal=True)
        pal = {"UK": RED, "Italy": "#c1121f", "US": AMBER, "Japan": "#8ab17d",
               "France": BLUE, "Germany": GRAY}
        for epi in ep.index:
            sub = long[long.episode == epi]
            sub = sub.set_index("channel").reindex(order).reset_index()
            nm = f"{epi} (control)" if epi == "Germany" else epi
            figd.add_scatter(x=sub["value"], y=sub["channel"], mode="markers+text",
                             marker=dict(size=17 if epi == "Germany" else 13,
                                         color=pal.get(epi, GRAY),
                                         symbol="diamond" if epi == "Germany" else "circle",
                                         line=dict(width=2 if epi == "Germany" else 0,
                                                   color="#333")),
                             text=[f"{x:.0f}" if x < 80 else "" for x in sub["value"]],
                             textposition=[("top left", "bottom left", "top right", "bottom right")[list(ep.index).index(epi) % 4]
                                           if x >= 90 else "top center" for x in sub["value"]], textfont=dict(size=9),
                             name=nm, hovertemplate=f"{nm}<br>%{{y}}: %{{x:.1f}}<extra></extra>")
        figd.update_layout(height=470, xaxis=dict(title="score 0 – 100", range=[0, 105]),
                           yaxis=dict(title="", autorange="reversed"),
                           legend=dict(orientation="h", y=-0.16),
                           margin=dict(l=10, r=20, t=30, b=10))
        st.plotly_chart(figd, width="stretch")
        st.caption("**CoreComparablePeak** uses the three cross-country comparable channels. "
                   "Germany (grey diamond) is the fiscal-expansion control: high on Rates but "
                   "low everywhere else — the pattern that separates a rates-only repricing "
                   "from a genuine multi-channel sovereign episode.")

    c = PROC / "stage6_controls.csv"
    if c.exists():
        st.subheader("False-positive controls (pre-specified non-crisis episodes)")
        with st.expander("Show false-positive control detail"):
            st.dataframe(pd.read_csv(c, index_col=0).rename(columns={"state": "monitor_state"}), width="stretch")
    m = PROC / "stage5_comparison.csv"
    if m.exists():
        st.subheader("Cross-country comparison (event → peak)")
        st.caption("Economic mechanism label is the event-study classification of what kind "
                   "of shock occurred.", help=HELP["mech"])
        with st.expander("Show cross-country event-to-peak detail"):
            st.dataframe(pd.read_csv(m, index_col=0).rename(columns={"classification": "Economic mechanism label"}), width="stretch")
    st.caption("Several non-crisis controls reached RatesStress above 90 without the multi-channel configuration observed in UK 2022 and Italy 2018.")

# ----------------------------------------------------------------- page 6
else:
    st.title("Root-cause diagnosis")
    st.caption("Measurement and deterministic attribution · not causal proof · not a forecast")
    country = st.selectbox("Country", ["US", "UK", "Italy", "France", "Germany", "Japan"], label_visibility="collapsed")
    r, state = RC.loc[country], CS.loc[country]
    alternative_origin = r.get("nearest_alternative_origin", "")
    origin_note = (f"{r['origin_robustness'].replace('-', ' ').title()} vs {alternative_origin}"
                   if pd.notna(alternative_origin) and alternative_origin else r['origin_robustness'].replace('-', ' ').title())
    ev = json.loads(r["evidence"])
    ordered = sorted(ev.items(), key=lambda x: x[1]["score"], reverse=True)
    labels = {"inflation": "Inflation", "monetary_real_rate": "Monetary / real-rate", "fiscal_term_premium": "Fiscal / term premium", "sovereign_credibility": "Sovereign credibility", "funding_liquidity": "Funding / liquidity", "growth_reflation": "Growth / reflation", "risk_off": "Risk-off", "global_macro": "Global macro", "technical": "Technical / positioning"}
    co_leads = " · ".join(labels[key] for key, _ in ordered[:2])
    takeaway = (f"Stress is elevated; local excess is meaningful at {r['country_specific_excess']:+.1f}. "
                "No single dominant driver: fiscal / term-premium and monetary / real-rate are co-leading.")
    st.markdown(f"""<div class="research-kicker">{country} · as of {r['asof']} · {state['freshness_status']}</div>
<div class="research-sheet"><div class="research-state"><div><div class="research-label">Core comparable stress</div><div class="research-number">{r['core_stress']:.1f}</div><div class="research-muted">0–100 · {r['dynamics'].lower().replace('_', ' ')}</div></div><div><div class="research-label">LOO decomposition</div><div class="research-value">Global {r['global_component']:.1f} · Local {r['country_specific_excess']:+.1f}</div><div class="research-muted">same-date median of {int(r['peer_coverage'])} peer countries</div></div><div><div class="research-label">Stress origin</div><div class="research-value">{r['origin']}</div><div class="research-muted">{origin_note}</div></div></div><div class="research-diagnostic"><b>{r['primary_driver']}</b> — {co_leads}.<br>Transmission: {r['transmission']} · Market relief: {r['market_relief']} · Resolution: {r['underlying_resolution']}</div></div>""", unsafe_allow_html=True)
    st.markdown(f"<div class='research-takeaway'>{takeaway}</div>", unsafe_allow_html=True)
    st.markdown("<div class='research-kicker'>Root-cause attribution</div>", unsafe_allow_html=True)
    ranked = [(key, value) for key, value in ordered if value["score"] > 0]
    fig = go.Figure(go.Bar(x=[x[1]["score"] for x in ranked], y=[labels[x[0]] for x in ranked], orientation="h", text=[f"{x[1]['score']:.0f}" for x in ranked], textposition="outside", marker_color=["#1f4e79" if i < 2 else "#8d99a6" for i, _ in enumerate(ranked)]))
    fig.update_layout(height=315, xaxis=dict(range=[0, 100], title="Diagnostic support index"), yaxis=dict(autorange="reversed"), margin=dict(l=10, r=45, t=5, b=30), showlegend=False)
    st.plotly_chart(fig, width="stretch")
    st.caption("Overlapping deterministic diagnostic indices — not probabilities, independent evidence, or precise likelihood rankings.")
    st.markdown("<div class='research-kicker'>Evidence ledger · leading explanations</div>", unsafe_allow_html=True)
    def brief(item):
        return (item.replace("real yield rose ", "Real yield ")
                    .replace("30Y breakeven rose ", "Breakeven ")
                    .replace("rate gauge rose ", "Rate gauge ")
                    .replace("long-rate gauge rose ", "Long-rate gauge ")
                    .replace("country-specific excess is elevated (", "Country-specific excess ")
                    .replace("country-specific excess is ", "Country-specific excess ")
                    .replace("domestic currency weakened ", "Domestic currency ")
                    .replace("local-currency gold excess was ", "Local-gold excess ")
                    .replace("funding stress remained orderly (", "Funding stress orderly ")
                    .replace("financial transmission stress was ", "Transmission stress ")
                    .replace(" over 20D", " / 20D")
                    .replace("breakeven was contained (", "Breakeven ")
                    .replace(")", ""))
    ledger = []
    for key, value in ordered[:3]:
        tokens = lambda items: "".join(f"<span class='research-token'>{brief(item)}</span>" for item in items) or "None"
        ledger.append(f"<div class='research-hypothesis'><div class='research-hypothesis-head'>{labels[key]} <span class='research-hypothesis-score'>{value['score']:.0f}</span></div><div class='research-evidence-line'><b>SUPPORT</b> {tokens(value['support'])}</div><div class='research-evidence-line'><b>CONTRADICT</b> {tokens(value['contradict'])}</div><div class='research-evidence-line'><b>UNAVAILABLE</b> {tokens(value['unavailable'])}</div></div>")
    st.markdown("".join(ledger), unsafe_allow_html=True)
    with st.expander("Lower-ranked diagnostic indices", expanded=False):
        st.dataframe(pd.DataFrame([(labels[k], v['score']) for k, v in ordered[3:]], columns=["Hypothesis", "Support index"]), width="stretch", hide_index=True)
    st.markdown("<div class='research-kicker'>Global vs country-specific stress</div>", unsafe_allow_html=True)
    g = GD[GD.country == country].copy(); g["date"] = pd.to_datetime(g["date"]); g = _tail(g.set_index("date"), 1)
    gf = go.Figure()
    for col, name, color in [("ObservedCoreStress", "Observed Core Stress", RED), ("GlobalComponent", "LOO Global Component", BLUE), ("CountrySpecificExcess", "Country-Specific Excess", AMBER)]:
        gf.add_scatter(x=g.index, y=g[col], name=name, line=dict(color=color, width=2.3), mode="lines")
        gf.add_scatter(x=[g.index[-1]], y=[g[col].iloc[-1]], mode="markers+text", text=[f"{name}: {g[col].iloc[-1]:.1f}"], textposition="middle right", marker=dict(color=color, size=7), showlegend=False)
    gf.add_hline(y=0, line_dash="solid", line_color="#7d8995", line_width=1.3); gf.update_layout(height=310, yaxis_title="score / excess points", margin=dict(l=45, r=210, t=8, b=28))
    st.plotly_chart(gf, width="stretch", config={"displayModeBar": False})
    st.caption("LOO Global Component is the same-date peer median. Country-Specific Excess is observed core stress less that component.")
    st.markdown(f"<div class='research-summary'><span><b>Dynamics</b> {r['change_5d']:+.1f} / 5D · {r['change_20d']:+.1f} / 20D</span><span><b>Persistence</b> {r['persistence_sessions']} sessions</span><span><b>Breadth</b> {r['comparable_breadth']} comparable · {r['extended_breadth']} extended</span><span><b>Confidence</b> {r['diagnostic_confidence']} · {'; '.join(json.loads(r['confidence_limitations']))}</span></div>", unsafe_allow_html=True)
    st.markdown("<div class='research-kicker'>Historical context</div>", unsafe_allow_html=True)
    st.caption("Fixed historical cases provide context for the current diagnostic profile; they are not a fitted classification benchmark.")
    matrix = RH.pivot(index="case", columns=None, values=None) if False else RH
    heat_cols = [k for k in ["inflation", "monetary_real_rate", "fiscal_term_premium", "sovereign_credibility", "funding_liquidity", "growth_reflation", "risk_off", "global_macro"] if k in matrix]
    heat = matrix.set_index("case")[heat_cols].rename(columns=labels)
    fig_heat = px.imshow(heat, color_continuous_scale="YlOrRd", zmin=0, zmax=100, text_auto=".0f", aspect="auto", labels=dict(color="Diagnostic support"))
    fig_heat.update_layout(height=300, margin=dict(l=10, r=15, t=5, b=10), coloraxis_colorbar=dict(len=.7, thickness=10))
    with st.expander("Open full historical matrix", expanded=False):
        st.plotly_chart(fig_heat, width="stretch", config={"displayModeBar": False})
    md = (DASH / "ai_context" / f"{country}_current_context.md").read_text()
    js = (DASH / "ai_context" / f"{country}_current_context.json").read_text()
    with st.expander("Research exports", expanded=False):
        c1, c2 = st.columns(2)
        c1.download_button("AI context (.md)", md, file_name=f"{country}_current_context.md", mime="text/markdown")
        c2.download_button("JSON", js, file_name=f"{country}_current_context.json", mime="application/json")
    st.caption("No AI API is called. This export can optionally be pasted into ChatGPT, Claude, or another model for current-news interpretation.")

st.sidebar.subheader("Data freshness")
st.sidebar.dataframe(FR[["source", "frequency", "latest"]], width="stretch", hide_index=True)
