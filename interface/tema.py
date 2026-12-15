"""Visual de terminal de tesouraria: fundo escuro, Inter, números tabulares."""
import streamlit as st

CORES = {
    "fundo": "#0B0E13", "painel": "#141922", "borda": "#222A35", "texto": "#E7EAF0",
    "quieto": "#9AA4B2", "ambar": "#F2A93B", "azul": "#5AA9FF", "violeta": "#B58CFF",
    "cinza": "#5D6878", "verde": "#3CC48F", "vermelho": "#FF8A8A", "margem": "#8FB8E8",
}
# uma cor por indexador
INDEXADOR = {"pre": ("Pré", "#F2A93B"), "cdi": ("CDI", "#5AA9FF"), "selic": ("Selic", "#5AA9FF"),
             "ipca": ("IPCA", "#B58CFF"), "sem": ("Sem índice", "#3A4453")}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, .stApp { font-family: 'Inter', sans-serif; }
[data-testid="stHeader"] { background: transparent; height: 0; }
[data-testid="stMainBlockContainer"], .block-container { padding-top: 1.2rem; max-width: 1320px; }
[data-testid="stSidebar"] { border-right: 1px solid #222A35; }
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] { padding: 4px 10px; min-height: 34px; }
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] p { font-size: 13px; }
.m { font-variant-numeric: tabular-nums; font-feature-settings: 'tnum', 'cv01'; }
.pn { background:#141922; border:1px solid #222A35; border-radius:6px; padding:16px; margin-bottom: 4px; }
.h, p.h, span.h { font-size:11px !important; letter-spacing:.08em; text-transform:uppercase; color:#9AA4B2; font-weight:600; margin:0; }
.q { color:#9AA4B2; }
.kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:12px; margin-bottom: 12px; }
.kpi-v { font-size:26px; margin-top:8px; font-variant-numeric: tabular-nums; }
.kpi-s { font-size:12px; color:#9AA4B2; margin-top:4px; }
.t { width:100%; border-collapse:separate; border-spacing:0; font-size:12.5px; }
.t th { font-size:10.5px; text-transform:uppercase; letter-spacing:.06em; color:#9AA4B2; font-weight:600; text-align:left; padding:8px 10px; border-bottom:1px solid #2A3341; }
.t td { padding:9px 10px; border-bottom:1px solid #1E2530; vertical-align:top; color:#E7EAF0; }
.t tbody tr:last-child td { border-bottom:0; }
.t tfoot td { border-top:1px solid #2A3341; font-weight:600; }
.t .r { text-align:right; }
.ch { display:inline-block; font-size:11px; padding:2px 7px; border-radius:3px; font-weight:600; color:#0B0E13; white-space:nowrap; }
.barra { height:8px; background:#1E2530; border-radius:4px; position:relative; }
.faixa { display:grid; grid-template-columns:repeat(12,minmax(0,1fr)); gap:4px; font-size:11px; text-align:center; }
.faixa div { border-radius:3px; padding:6px 0; }
.topo { display:flex; flex-wrap:wrap; align-items:baseline; gap:8px 26px; font-size:12px; }
.alerta { background:#2A1416; border:1px solid #7A2E34; border-radius:6px; padding:12px 16px; color:#FFB4B4; font-weight:600; }
.destaque { background:#17140E; border:1px solid #4A3A1C; border-radius:6px; padding:16px; }
.marca { font-size:11px; color:#F2A93B; letter-spacing:.1em; font-weight:600; }
div[data-testid="stVerticalBlockBorderWrapper"] { background:#141922; }
.stButton button[kind="primary"] { color:#14100A; font-weight:600; }
</style>
"""


def aplicar() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
