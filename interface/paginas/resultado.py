"""L3 · Resultado: margem financeira e resultado de mercado, sempre separados."""
import streamlit as st

from motor import metricas
from motor.formato import num, pct, sinal

from .. import posicoes
from ..componentes import cabecalho, esc, guarda, html, kpi, kpis, painel, tabela, titulo
from ..estado import ctx

ALTURA = 170


def _grafico(resultados: list[dict]) -> str:
    maximo = max([r["margem"] + max(r["resultado_mercado"], 0) for r in resultados] + [0.01])
    perda_max = max([r["perdas_credito"] + max(-r["resultado_mercado"], 0) for r in resultados] + [0])
    base = 22 + round(perda_max / maximo * ALTURA)
    cols = []
    for r in resultados:
        hm = round(max(r["margem"], 0) / maximo * ALTURA)
        hmerc = round(max(r["resultado_mercado"], 0) / maximo * ALTURA)
        hperda = round((r["perdas_credito"] + max(-r["resultado_mercado"], 0)) / maximo * ALTURA)
        cor_txt = "#FF8A8A" if r["perdas_credito"] else "#9AA4B2"
        cols.append(f"""<div style="position:relative;height:{base + ALTURA + 24}px">
        <div style="position:absolute;left:0;right:0;bottom:{base}px;height:1px;background:#2E3846"></div>
        <div style="position:absolute;left:18%;right:18%;bottom:{base}px;height:{hm}px;background:#8FB8E8"></div>
        <div style="position:absolute;left:18%;right:18%;bottom:{base + hm}px;height:{hmerc}px;background:#F2A93B"></div>
        <div style="position:absolute;left:18%;right:18%;bottom:{base - hperda}px;height:{hperda}px;background:#FF8A8A"></div>
        <span style="position:absolute;left:0;right:0;bottom:{base + hm + hmerc + 4}px;color:{cor_txt}">{num(r['lucro'])}</span>
        <span style="position:absolute;left:0;right:0;bottom:0">T{r['trimestre']}</span></div>""")
    legenda = """<div style="display:flex;gap:14px;font-size:11.5px;color:#9AA4B2;margin-bottom:10px">
    <span><span style="display:inline-block;width:9px;height:9px;background:#8FB8E8;border-radius:2px"></span> margem financeira</span>
    <span><span style="display:inline-block;width:9px;height:9px;background:#F2A93B;border-radius:2px"></span> resultado de mercado</span>
    <span><span style="display:inline-block;width:9px;height:9px;background:#FF8A8A;border-radius:2px"></span> perdas (calote)</span></div>"""
    return (legenda + f'<div class="m" style="display:grid;grid-template-columns:repeat({max(len(resultados), 4)},minmax(0,1fr));'
            f'gap:10px;font-size:11px;text-align:center;color:#9AA4B2">' + "".join(cols) + "</div>")


def _ponte(ant: dict, atu: dict) -> str:
    emp_a = sum(v for k, v in ant["receitas"].items() if k not in ("interbancaria",) and not k.startswith("lft"))
    emp_b = sum(v for k, v in atu["receitas"].items() if k not in ("interbancaria",) and not k.startswith("lft"))
    tit_a = sum(v for k, v in ant["receitas"].items() if k == "interbancaria" or k.startswith("lft"))
    tit_b = sum(v for k, v in atu["receitas"].items() if k == "interbancaria" or k.startswith("lft"))
    dep_a, dep_b = sum(ant["despesas"].values()), sum(atu["despesas"].values())
    passos = [("Juros dos empréstimos", emp_b - emp_a), ("Juros de títulos e aplicações", tit_b - tit_a),
              ("Custo dos depósitos", -(dep_b - dep_a)), ("Custos fixos", -(atu["custos"] - ant["custos"]))]
    linhas = [f'<div style="display:flex;justify-content:space-between"><span>Margem do T{ant["trimestre"]}</span><span class="m">{num(ant["margem"])}</span></div>']
    for nome, v in passos:
        cor = "#3CC48F" if v > 0.0005 else "#FF8A8A" if v < -0.0005 else "#9AA4B2"
        linhas.append(f'<div style="display:flex;justify-content:space-between"><span>{nome}</span><span class="m" style="color:{cor}">{sinal(v)}</span></div>')
    linhas.append(f'<div style="display:flex;justify-content:space-between;border-top:1px solid #2A3341;padding-top:8px;font-weight:600"><span>Margem do T{atu["trimestre"]}</span><span class="m">{num(atu["margem"])}</span></div>')
    return '<div style="display:flex;flex-direction:column;gap:10px;font-size:12.5px">' + "".join(linhas) + "</div>"


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "resultado"):
        return
    b = c.banco
    resultados = [s["resultado"] for s in c.snaps if s.get("resultado")]
    titulo("Resultado", "De onde veio o lucro · margem financeira e resultado de mercado nunca se misturam",
           "Valores em R$ milhões")
    if resultados:
        r = resultados[-1]
        lucros = [x["lucro"] for x in resultados]
        pls = [s["banco"]["patrimonio"] for s in c.snaps]
        roe = metricas.roe_12m(lucros, pls)
        kpis([
            kpi(f"Lucro do T{r['trimestre']}", num(r["lucro"]), "margem + mercado − perdas"),
            kpi("Margem financeira", num(r["margem"]), "juros recebidos − pagos − custos", "#8FB8E8"),
            kpi("Resultado de mercado", sinal(r["resultado_mercado"]), "variação de preço dos títulos", "#F2A93B"),
            kpi("Perdas de crédito", num(r["perdas_credito"]), "calotes do trimestre",
                "#FF8A8A" if r["perdas_credito"] else None),
            kpi("Lucro acumulado", num(sum(lucros)), f"em {len(lucros)} tri" + (f" · ROE 12m {pct(roe, 1)}" if roe else "")),
        ])
        col1, col2 = st.columns([2, 1])
        with col1:
            html(painel("Lucro por trimestre", _grafico(resultados)))
        with col2:
            if len(resultados) >= 2:
                html(painel(f"Ponte da margem · T{resultados[-2]['trimestre']} → T{r['trimestre']}",
                            '<p style="margin:0 0 12px;font-size:12px;color:#9AA4B2">O que fez a margem mudar de um trimestre para o outro</p>'
                            + _ponte(resultados[-2], r)))
            else:
                html(painel("Ponte da margem", '<p class="q" style="font-size:13px">Aparece a partir do segundo trimestre fechado.</p>'))
    else:
        html('<div class="pn" style="margin-bottom:12px"><p style="margin:0;color:#C3CAD5">O primeiro resultado aparece no fechamento do T1. Abaixo, a margem prevista para ele.</p></div>')

    mp = metricas.margem_prevista(b)
    nomes = posicoes.nomes(b)
    taxas = {e.id: (pct(e.taxa) if e.indexador == "pre" else f"CDI + {pct(e.taxa)}") for e in b.emprestimos}
    saldos = {e.id: e.saldo for e in b.emprestimos}
    saldos.update({t.id: t.valor for t in b.titulos})
    taxas.update({t.id: "Selic" for t in b.titulos})
    saldos["interbancaria"], taxas["interbancaria"] = b.interbancaria, "100% CDI"
    rec = sorted(mp["receitas"].items(), key=lambda kv: -kv[1])
    col3, col4 = st.columns(2)
    with col3:
        html(painel("Quem gera margem · próximo trimestre, às taxas de hoje", tabela(
            [("Receita", "l"), ("Saldo", "r"), ("Taxa", "l"), ("No tri", "r")],
            [[f"<strong>{esc(nomes.get(k, k))}</strong>", num(saldos.get(k, 0), 1), taxas.get(k, ""), "+" + num(v)] for k, v in rec],
            ["Receitas", "", "", "+" + num(sum(mp["receitas"].values()))], [46, 16, 22, 16])))
    with col4:
        html(painel("Quem consome margem", tabela(
            [("Despesa", "l"), ("Saldo", "r"), ("Custo", "l"), ("No tri", "r")],
            [["<strong>Depósitos</strong>", num(b.depositos, 1), f"{num(b.taxa_depositos * 100, 0)}% CDI", "−" + num(mp["despesas"]["depositos"])],
             ["<strong>Custos fixos do banco</strong>", "—", f"R$ {num(b.custo_fixo_anual, 0)} mi/ano", "−" + num(mp["custos"])]],
            ["Despesas", "", "", "−" + num(sum(mp["despesas"].values()) + mp["custos"])], [46, 16, 22, 16])
            + f'<div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:14px;padding-top:12px;border-top:1px solid #2A3341">'
              f'<span style="font-weight:600">Margem prevista para o T{c.trimestre + 1}</span><span class="m" style="font-size:20px;color:#8FB8E8">{num(mp["margem"])}</span></div>'))
