import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from data.matches import MATCHES, CATEGORY_CONFIG

st.set_page_config(
    page_title="Superclásico — ¿Quién es el padre?",
    page_icon="⚽",
    layout="wide",
)

st.markdown("""
<style>
/* ── Fondo y fuente base ── */
.stApp { background-color: #0e1117; }
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* ── Ocultar decoración Streamlit ── */
#MainMenu, footer, header { visibility: hidden; }

/* ── Título principal ── */
h1 { font-size: 1.8rem !important; letter-spacing: -0.5px; }
@media (max-width: 768px) { h1 { font-size: 1.3rem !important; } }

/* ── Tarjetas de métricas ── */
[data-testid="metric-container"] {
    background: #1c1f26;
    border-radius: 12px;
    padding: 1rem 1.2rem;
    border: 1px solid #2a2d35;
}
/* River — borde rojo */
[data-testid="column"]:first-child [data-testid="metric-container"] {
    border-left: 4px solid #cc0000;
}
/* Boca — borde azul */
[data-testid="column"]:last-child [data-testid="metric-container"] {
    border-left: 4px solid #003087;
}
[data-testid="stMetricValue"] { font-size: 2rem !important; font-weight: 700; }
@media (max-width: 768px) {
    [data-testid="stMetricValue"] { font-size: 1.4rem !important; }
}

/* ── Bloque central "quién es el padre" ── */
[data-testid="column"]:nth-child(2) {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
}

/* ── Tabs ── */
[data-testid="stTabs"] button {
    font-size: 0.82rem;
    padding: 0.4rem 0.8rem;
}
@media (max-width: 768px) {
    [data-testid="stTabs"] button { font-size: 0.72rem; padding: 0.3rem 0.5rem; }
}

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background-color: #13161e;
    border-right: 1px solid #2a2d35;
}
[data-testid="stSidebar"] .stSlider > div { padding-top: 0.2rem; }
[data-testid="stSidebar"] h2 { font-size: 0.85rem !important; color: #aaa; text-transform: uppercase; letter-spacing: 0.08em; }

/* ── Dataframe ── */
[data-testid="stDataFrame"] { border-radius: 8px; overflow: hidden; }

/* ── Divider ── */
hr { border-color: #2a2d35 !important; margin: 0.8rem 0; }
</style>
""", unsafe_allow_html=True)

FILTER_GROUPS = {
    "Copa Libertadores":    {"libertadores_final", "libertadores_groups", "libertadores_qf", "libertadores_r16", "libertadores_sf"},
    "Torneo local":         {"pro_league", "pro_league_playoff", "amateur_league"},
    "Copas locales":        {"copa_argentina", "other_domestic", "supercopa_arg", "amateur_cup"},
    "Copas internacionales":{"sudamericana_sf", "other_intl"},
    "Amistosos":            {"friendly"},
}

# ─────────────────────────────────────────────────────────────────
# DATOS
# ─────────────────────────────────────────────────────────────────

@st.cache_data
def load_data():
    df = pd.DataFrame(MATCHES)
    df["date"] = pd.to_datetime(df["date"])
    df["year"] = df["date"].dt.year
    df["is_amateur"] = df["competition_cat"].isin(["amateur_league", "amateur_cup"])
    df["is_friendly"] = df["competition_cat"] == "friendly"
    return df

df_all = load_data()

# ─────────────────────────────────────────────────────────────────
# SIDEBAR — CONFIGURACIÓN DE PESOS
# ─────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("⚙️ Configuración de pesos")

    st.subheader("Incluir en el análisis")
    include_amateur = st.checkbox("Era Amateur (1913–1930)", value=False)
    include_friendly = st.checkbox("Amistosos", value=False)

    st.divider()
    st.subheader("Pesos por categoría")
    weights = {}
    for cat, cfg in CATEGORY_CONFIG.items():
        if cat in ["amateur_league", "amateur_cup"] and not include_amateur:
            weights[cat] = cfg["default"]
            continue
        if cat == "friendly" and not include_friendly:
            weights[cat] = cfg["default"]
            continue
        weights[cat] = st.slider(
            cfg["label"],
            min_value=0.0,
            max_value=30.0,
            value=float(cfg["default"]),
            step=0.5,
            key=f"w_{cat}",
        )

    st.divider()
    st.subheader("Multiplicadores de localía")
    mult_home   = st.slider("× Victoria de local",    0.5, 2.0, 1.0, 0.1)
    mult_away   = st.slider("× Victoria de visitante", 0.5, 2.0, 1.2, 0.1)
    mult_neutral= st.slider("× Victoria en cancha neutral", 0.5, 2.0, 1.1, 0.1)

    st.divider()
    st.subheader("Penales y empates")
    pen_factor  = st.slider("Peso de victoria en penales (sobre el peso del partido)", 0.0, 1.0, 0.3, 0.05,
                            help="Ej: 0.3 = el equipo que gana por penales se lleva 30% del peso del partido")
    draw_factor = st.slider("Peso del empate para cada equipo", 0.0, 0.5, 0.0, 0.05,
                            help="0 = el empate no suma a nadie. 0.5 = cada equipo se lleva 50% del peso")

    st.divider()
    st.subheader("Bonus Campeón")
    campeon_multiplier = st.slider(
        "Multiplicador extra si el equipo eliminó al rival Y ganó la copa",
        1.0, 5.0, 2.0, 0.05,
        help="Aplica solo en copas internacionales con eliminación directa. Ej: 2.0 = doble peso a esa victoria"
    )

    st.divider()
    st.subheader("Paternidad")
    paternity_weight = st.slider(
        "¿Cuánto pesa 1 año de paternidad en el score final?",
        0.0, 10.0, 0.0, 0.05,
        help="0 = no se agrega al score total. Se suma por año que un equipo estuvo 'arriba'."
    )

# ─────────────────────────────────────────────────────────────────
# MODELO DE SCORING
# ─────────────────────────────────────────────────────────────────

def score_match(row, weights, mult_home, mult_away, mult_neutral,
                pen_factor, draw_factor, campeon_multiplier,
                include_amateur, include_friendly):
    """Devuelve (boca_score, river_score) para un partido."""
    if row["is_amateur"] and not include_amateur:
        return 0.0, 0.0
    if row["is_friendly"] and not include_friendly:
        return 0.0, 0.0

    base = weights.get(row["competition_cat"], 1.0)

    # Venue multiplier (aplica al ganador)
    def venue_mult(winner_team, home_team, venue_type):
        if venue_type == "Neutral":
            return mult_neutral
        if winner_team == home_team:
            return mult_home
        return mult_away

    boca_score = 0.0
    river_score = 0.0

    result = row["result"]
    pen_winner = row["pen_winner"]
    home_team = row["home_team"]
    venue_type = row["venue_type"]
    campeon_bonus = row["campeon_bonus"]

    # Resultado regular
    if result == "Boca":
        vm = venue_mult("Boca", home_team, venue_type)
        boca_score += base * vm
    elif result == "River":
        vm = venue_mult("River", home_team, venue_type)
        river_score += base * vm
    else:  # Draw
        # Empate da draw_factor a cada uno (por defecto 0)
        boca_score += base * draw_factor
        river_score += base * draw_factor

    # Penales (bonus adicional sobre el peso base del partido)
    if pen_winner == "Boca":
        boca_score += base * pen_factor
    elif pen_winner == "River":
        river_score += base * pen_factor

    # Bonus campeón (solo en eliminaciones directas, no en fase de grupos)
    is_group_stage = row["competition_cat"] in {"libertadores_groups"}
    if not is_group_stage:
        if campeon_bonus == "Boca" and boca_score > 0:
            boca_score *= campeon_multiplier
        elif campeon_bonus == "River" and river_score > 0:
            river_score *= campeon_multiplier

    return round(boca_score, 4), round(river_score, 4)


# Aplicar scoring
df = df_all.copy()
scores = df.apply(
    lambda r: score_match(r, weights, mult_home, mult_away, mult_neutral,
                          pen_factor, draw_factor, campeon_multiplier,
                          include_amateur, include_friendly),
    axis=1,
    result_type="expand",
)
df[["boca_score", "river_score"]] = scores

# Filtrar partidos activos (ambos scores 0 si excluidos)
df_active = df[(df["boca_score"] > 0) | (df["river_score"] > 0) |
               (df["result"] == "Draw")]  # incluir empates aunque sean 0

# ─────────────────────────────────────────────────────────────────
# PATERNIDAD ANUAL
# ─────────────────────────────────────────────────────────────────

def compute_paternity(df_active, include_amateur, include_friendly):
    df_pat = df_active.copy()
    if not include_amateur:
        df_pat = df_pat[~df_pat["is_amateur"]]
    if not include_friendly:
        df_pat = df_pat[~df_pat["is_friendly"]]

    # Wins simples (raw) acumuladas por año
    df_pat["boca_win"] = (df_pat["result"] == "Boca").astype(int)
    df_pat["river_win"] = (df_pat["result"] == "River").astype(int)

    yearly = df_pat.groupby("year").agg(
        boca_wins=("boca_win", "sum"),
        river_wins=("river_win", "sum"),
        boca_pts=("boca_score", "sum"),
        river_pts=("river_score", "sum"),
    ).reset_index()

    yearly = yearly.sort_values("year")
    yearly["cum_boca_wins"] = yearly["boca_wins"].cumsum()
    yearly["cum_river_wins"] = yearly["river_wins"].cumsum()
    yearly["cum_boca_pts"] = yearly["boca_pts"].cumsum()
    yearly["cum_river_pts"] = yearly["river_pts"].cumsum()

    yearly["padre_wins"] = yearly.apply(
        lambda r: "Boca" if r["cum_boca_wins"] > r["cum_river_wins"]
        else ("River" if r["cum_river_wins"] > r["cum_boca_wins"] else "Empate"),
        axis=1,
    )
    yearly["padre_pts"] = yearly.apply(
        lambda r: "Boca" if r["cum_boca_pts"] > r["cum_river_pts"]
        else ("River" if r["cum_river_pts"] > r["cum_boca_pts"] else "Empate"),
        axis=1,
    )
    return yearly

yearly = compute_paternity(df_active, include_amateur, include_friendly)

boca_years_wins  = (yearly["padre_wins"] == "Boca").sum()
river_years_wins = (yearly["padre_wins"] == "River").sum()
boca_years_pts   = (yearly["padre_pts"] == "Boca").sum()
river_years_pts  = (yearly["padre_pts"] == "River").sum()

# Score final incluyendo paternidad
total_boca_score  = df["boca_score"].sum() + boca_years_pts * paternity_weight
total_river_score = df["river_score"].sum() + river_years_pts * paternity_weight

# ─────────────────────────────────────────────────────────────────
# HEADER
# ─────────────────────────────────────────────────────────────────

st.title("⚽ Superclásico — ¿Quién es el padre?")
st.caption("Análisis ponderado de la rivalidad River Plate vs Boca Juniors | Datos: RSSSF hasta 2024")

# ─────────────────────────────────────────────────────────────────
# TARJETAS PRINCIPALES
# ─────────────────────────────────────────────────────────────────

col1, col2, col3 = st.columns([2, 1, 2])

with col1:
    st.metric(
        "🔴 River Plate",
        f"{total_river_score:,.1f} pts",
        delta=f"{total_river_score - total_boca_score:+.1f} vs Boca",
        delta_color="normal" if total_river_score >= total_boca_score else "inverse",
    )

with col2:
    if total_river_score > total_boca_score:
        winner_label = "🏆 River es el padre"
        diff_pct = (total_river_score / total_boca_score - 1) * 100 if total_boca_score > 0 else 0
        st.markdown(f"### {winner_label}")
        st.caption(f"+{diff_pct:.1f}% de ventaja")
    elif total_boca_score > total_river_score:
        winner_label = "🏆 Boca es el padre"
        diff_pct = (total_boca_score / total_river_score - 1) * 100 if total_river_score > 0 else 0
        st.markdown(f"### {winner_label}")
        st.caption(f"+{diff_pct:.1f}% de ventaja")
    else:
        st.markdown("### ⚖️ Empate técnico")

with col3:
    st.metric(
        "🔵🟡 Boca Juniors",
        f"{total_boca_score:,.1f} pts",
        delta=f"{total_boca_score - total_river_score:+.1f} vs River",
        delta_color="normal" if total_boca_score >= total_river_score else "inverse",
    )

st.divider()

# ─────────────────────────────────────────────────────────────────
# TABS
# ─────────────────────────────────────────────────────────────────

tab1, tab2, tab3, tab4 = st.tabs([
    "📊 Resumen por categoría",
    "📅 Paternidad histórica",
    "📈 Score acumulado",
    "🗂️ Partidos detallados",
])

# ── TAB 1: Resumen por categoría ──────────────────────────────────
with tab1:
    summary = df.groupby("competition_cat").agg(
        partidos=("result", "count"),
        boca_wins=("result", lambda x: (x == "Boca").sum()),
        river_wins=("result", lambda x: (x == "River").sum()),
        draws=("result", lambda x: (x == "Draw").sum()),
        boca_pts=("boca_score", "sum"),
        river_pts=("river_score", "sum"),
    ).reset_index()

    summary["label"] = summary["competition_cat"].map(
        {k: v["label"] for k, v in CATEGORY_CONFIG.items()}
    )
    summary = summary[summary["partidos"] > 0].sort_values("boca_pts", ascending=False)

    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Score ponderado por categoría")
        fig_bar = go.Figure()
        fig_bar.add_bar(
            y=summary["label"], x=summary["river_pts"],
            name="River", marker_color="#cc0000", orientation="h"
        )
        fig_bar.add_bar(
            y=summary["label"], x=summary["boca_pts"],
            name="Boca", marker_color="#003087", orientation="h"
        )
        fig_bar.update_layout(barmode="group", height=500,
                              xaxis_title="Score ponderado", yaxis_title="")
        st.plotly_chart(fig_bar, use_container_width=True)

    with col_b:
        st.subheader("Victorias en bruto por categoría")
        fig_w = go.Figure()
        fig_w.add_bar(
            y=summary["label"], x=summary["river_wins"],
            name="River", marker_color="#cc0000", orientation="h"
        )
        fig_w.add_bar(
            y=summary["label"], x=summary["boca_wins"],
            name="Boca", marker_color="#003087", orientation="h"
        )
        fig_w.update_layout(barmode="group", height=500,
                             xaxis_title="Victorias", yaxis_title="")
        st.plotly_chart(fig_w, use_container_width=True)

    st.dataframe(
        summary[["label", "partidos", "boca_wins", "river_wins", "draws",
                 "boca_pts", "river_pts"]].rename(columns={
            "label": "Categoría", "partidos": "Partidos",
            "boca_wins": "Boca W", "river_wins": "River W", "draws": "Empates",
            "boca_pts": "Boca pts", "river_pts": "River pts",
        }).style.format({"Boca pts": "{:.1f}", "River pts": "{:.1f}"}),
        use_container_width=True, hide_index=True,
    )

# ── TAB 2: Paternidad histórica ──────────────────────────────────
with tab2:
    st.subheader("¿Quién fue el padre cada año?")
    st.caption("Basado en victorias acumuladas (raw). El equipo con más victorias totales hasta ese año es 'el padre'.")

    col_p1, col_p2 = st.columns(2)
    with col_p1:
        st.metric("Años que River fue el padre (por victorias)", f"{river_years_wins} años")
        st.metric("Años que Boca fue el padre (por victorias)", f"{boca_years_wins} años")
    with col_p2:
        st.metric("Años que River fue el padre (por score ponderado)", f"{river_years_pts} años")
        st.metric("Años que Boca fue el padre (por score ponderado)", f"{boca_years_pts} años")

    # Timeline chart — color por quién es el padre
    color_map = {"Boca": "#003087", "River": "#cc0000", "Empate": "#888888"}
    yearly_plot = yearly.copy()
    yearly_plot["color_wins"] = yearly_plot["padre_wins"].map(color_map)

    fig_pat = go.Figure()
    fig_pat.add_scatter(
        x=yearly["year"], y=yearly["cum_river_wins"],
        name="River (acumulado)", line=dict(color="#cc0000", width=2),
        mode="lines",
    )
    fig_pat.add_scatter(
        x=yearly["year"], y=yearly["cum_boca_wins"],
        name="Boca (acumulado)", line=dict(color="#003087", width=2),
        mode="lines",
    )
    fig_pat.update_layout(
        title="Victorias acumuladas a lo largo del tiempo",
        xaxis_title="Año", yaxis_title="Victorias acumuladas",
        height=400,
    )
    st.plotly_chart(fig_pat, use_container_width=True)

    fig_pts = go.Figure()
    fig_pts.add_scatter(
        x=yearly["year"], y=yearly["cum_river_pts"],
        name="River (score ponderado)", line=dict(color="#cc0000", width=2),
        mode="lines",
    )
    fig_pts.add_scatter(
        x=yearly["year"], y=yearly["cum_boca_pts"],
        name="Boca (score ponderado)", line=dict(color="#003087", width=2),
        mode="lines",
    )
    fig_pts.update_layout(
        title="Score ponderado acumulado a lo largo del tiempo",
        xaxis_title="Año", yaxis_title="Score acumulado",
        height=400,
    )
    st.plotly_chart(fig_pts, use_container_width=True)

    # Tabla anual
    st.dataframe(
        yearly[["year", "boca_wins", "river_wins", "cum_boca_wins",
                "cum_river_wins", "padre_wins", "cum_boca_pts",
                "cum_river_pts", "padre_pts"]].rename(columns={
            "year": "Año",
            "boca_wins": "Boca W (año)", "river_wins": "River W (año)",
            "cum_boca_wins": "Boca W acum.", "cum_river_wins": "River W acum.",
            "padre_wins": "Padre (victorias)",
            "cum_boca_pts": "Boca pts acum.", "cum_river_pts": "River pts acum.",
            "padre_pts": "Padre (ponderado)",
        }).style.format({
            "Boca pts acum.": "{:.1f}", "River pts acum.": "{:.1f}",
        }),
        use_container_width=True, hide_index=True,
    )

# ── TAB 3: Score acumulado ──────────────────────────────────────
with tab3:
    st.subheader("Evolución del score ponderado acumulado por partido")
    df_sorted = df[
        (df["boca_score"] > 0) | (df["river_score"] > 0)
    ].sort_values("date").copy()
    df_sorted["cum_boca"] = df_sorted["boca_score"].cumsum()
    df_sorted["cum_river"] = df_sorted["river_score"].cumsum()
    df_sorted["match_label"] = df_sorted["date"].dt.strftime("%Y-%m-%d") + " · " + df_sorted["competition_name"]

    fig_cum = go.Figure()
    fig_cum.add_scatter(
        x=df_sorted["date"], y=df_sorted["cum_river"],
        name="River", line=dict(color="#cc0000", width=2), mode="lines",
        hovertext=df_sorted["match_label"],
    )
    fig_cum.add_scatter(
        x=df_sorted["date"], y=df_sorted["cum_boca"],
        name="Boca", line=dict(color="#003087", width=2), mode="lines",
        hovertext=df_sorted["match_label"],
    )
    fig_cum.update_layout(
        xaxis_title="Fecha", yaxis_title="Score ponderado acumulado",
        height=500,
    )
    st.plotly_chart(fig_cum, use_container_width=True)

# ── TAB 4: Partidos detallados ──────────────────────────────────
with tab4:
    st.subheader("Detalle partido a partido")

    # Filtros
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        selected_groups = st.multiselect(
            "Categoría", options=list(FILTER_GROUPS.keys()),
            default=list(FILTER_GROUPS.keys()),
        )
        selected_cats = set()
        for g in selected_groups:
            selected_cats |= FILTER_GROUPS[g]
    with col_f2:
        year_range = st.slider(
            "Rango de años",
            int(df["year"].min()), int(df["year"].max()),
            (int(df["year"].min()), int(df["year"].max())),
        )
    with col_f3:
        result_filter = st.multiselect(
            "Resultado", ["Boca", "River", "Draw"],
            default=["Boca", "River", "Draw"],
        )

    df_filtered = df[
        (df["competition_cat"].isin(selected_cats)) &
        (df["year"] >= year_range[0]) & (df["year"] <= year_range[1]) &
        (df["result"].isin(result_filter))
    ].sort_values("date", ascending=False)

    st.dataframe(
        df_filtered[[
            "date", "competition_name", "stage", "home_team", "away_team",
            "home_goals", "away_goals", "result", "pen_winner",
            "venue_type", "campeon_bonus", "boca_score", "river_score", "notes",
        ]].rename(columns={
            "date": "Fecha", "competition_name": "Competencia", "stage": "Instancia",
            "home_team": "Local", "away_team": "Visitante",
            "home_goals": "G.Local", "away_goals": "G.Visit.",
            "result": "Ganador", "pen_winner": "Pen.",
            "venue_type": "Cancha", "campeon_bonus": "Bonus campeón",
            "boca_score": "Pts Boca", "river_score": "Pts River",
            "notes": "Notas",
        }).style.format({"Pts Boca": "{:.2f}", "Pts River": "{:.2f}"}),
        use_container_width=True, hide_index=True, height=600,
    )

    st.caption(f"Mostrando {len(df_filtered)} de {len(df)} partidos totales en el dataset.")
