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
@import url('https://cdn.jsdelivr.net/npm/@tabler/icons-webfont@3.19.0/dist/tabler-icons-outline.min.css');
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
.bal-tit { display:flex; align-items:baseline; gap:8px; flex-wrap:nowrap; white-space:nowrap; margin:0 0 8px; }
.bal-tit b { font-size:20px; font-weight:600; }
.bal-tit .v { font-size:20px; font-weight:600; margin-left:auto; font-variant-numeric:tabular-nums; }
.bal-tag { min-width:0; overflow:hidden; text-overflow:ellipsis; font-size:12px; color:#C3CAD5; background:#232B37; padding:2px 9px; border-radius:999px; }
.bal-row { display:flex; height:40px; border-radius:6px; overflow:hidden; gap:2px; }
.bal-seg { font-size:12.5px; font-weight:600; display:flex; align-items:center; justify-content:center; gap:5px; white-space:nowrap; overflow:hidden; min-width:0; }
.bal-seg i { font-size:17px; }
.bal-sub { display:flex; gap:2px; margin-top:4px; }
.bal-sub div { font-size:11.5px; text-align:center; font-weight:600; min-width:0; white-space:nowrap; font-variant-numeric:tabular-nums; }
.bal-leg { display:flex; flex-wrap:wrap; gap:4px 14px; margin-top:8px; }
.bal-leg span { font-size:12px; color:#9AA4B2; display:flex; align-items:center; gap:6px; }
.bal-leg i.d { width:10px; height:10px; border-radius:2px; display:inline-block; }
@media (max-width:480px) { .bal-tit b, .bal-tit .v { font-size:18px; } .bal-tag { font-size:11px; padding:2px 7px; } }
.linha-kpi { display:flex; align-items:center; gap:12px; }
.linha-kpi .kpi-v { margin:0; margin-left:auto; }
.kpis2 { display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:12px; margin:12px 0; }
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
@media (max-width:640px) { .faixa { gap:2px; font-size:10px; } .faixa .f2 { display:none; } .faixa div { padding:7px 0; } }
[class*="st-key-bt_grande"] button { min-height:56px; }
[class*="st-key-bt_grande"] button p { font-size:16px !important; font-weight:600; }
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
