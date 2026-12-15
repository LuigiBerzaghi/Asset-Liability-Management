"""L2 · Balanço (ALM)."""
import streamlit as st

from motor import metricas
from motor.formato import num, pct

from .. import navegacao, posicoes
from ..componentes import cabecalho, chip_indexador, esc, guarda, html, painel, tabela, titulo
from ..estado import ctx
from ..tema import INDEXADOR

ALTURA = 360


def _coluna(partes: list[tuple[str, float, str]], total: float) -> str:
    blocos = []
    for rotulo, valor, chave in partes:
        if valor <= 1e-9:
            continue
        h = max(2, round(valor / total * ALTURA))
        cor = INDEXADOR[chave][1] if chave in INDEXADOR else "#2B3544"
        claro = chave in ("sem", "pl")
        cor = "#5D6878" if chave == "sem" else cor
        txt = esc(rotulo) if h >= 22 else ""
        blocos.append(f'<div style="height:{h}px;background:{cor};padding:{4 if h < 30 else 7}px 6px;'
                      f'color:{"#E7EAF0" if claro else "#0B0E13"};overflow:hidden;white-space:nowrap">{txt}</div>')
    return '<div style="display:flex;flex-direction:column;gap:2px">' + "".join(blocos) + "</div>"


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "balanco"):
        return
    b = c.banco
    mp = metricas.margem_prevista(b)
    titulo("Balanço (ALM)",
           "O banco que vocês receberam hoje" if c.trimestre == 0 else f"Cada posição com valor, prazo, indexador e remuneração · fechamento do T{c.trimestre}",
           f'<span class="m">Margem prevista 12m <span style="color:#3CC48F">{num(mp["margem"] * 4)}</span></span>')

    at = posicoes.ativo(b, c.nivel)
    ps = posicoes.passivo(b)
    esq, dir_ = st.columns([1, 2.4], gap="medium")
    with esq:
        col_a = _coluna([(f"{l['nome']} {num(l['valor'], 1)}", max(l["valor"], 0), l["idx"] if l["idx"] != "selic" else "cdi") for l in at], b.ativo)
        col_p = _coluna([(f"Depósitos {num(b.depositos, 1)}", b.depositos, "cdi"), ("Outras", b.outras_obrigacoes, "sem"),
                         (f"PL {num(b.patrimonio, 1)}", b.patrimonio, "pl")], b.passivo + b.patrimonio)
        html(painel("O banco em duas colunas", f"""<div class="m" style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;font-size:11px;font-weight:600">{col_a}{col_p}</div>
        <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin-top:8px;font-size:12px;color:#9AA4B2"><span>Ativo {num(b.ativo, 1)}</span><span>Passivo + PL {num(b.passivo + b.patrimonio, 1)}</span></div>"""))
        html(painel("As três perguntas do balanço", """<div style="display:flex;flex-direction:column;gap:8px;font-size:13px;line-height:1.45">
        <div><strong>O que é nosso?</strong> O ativo: caixa, títulos e empréstimos.</div>
        <div><strong>O que devemos?</strong> O passivo: depósitos e outras contas.</div>
        <div><strong>O que sobra?</strong> O patrimônio: ativo − passivo.</div></div>"""))
    with dir_:
        linhas = [[f"<strong>{esc(l['nome'])}</strong>", num(l["valor"], 1), num(l["valor"] / b.ativo * 100, 1),
                   chip_indexador(l["idx"]), esc(l["rem"]), esc(l["prazo"])] for l in at]
        media = sum(mp["receitas"].values()) * 4 / b.ativo if b.ativo else 0
        html(painel("Ativo · onde o dinheiro está", tabela(
            [("Posição", "l"), ("Valor", "r"), ("%", "r"), ("Indexador", "l"), ("Remuneração", "l"), ("Prazo", "l")],
            linhas, ["Total do ativo", num(b.ativo, 1), "100", "", f"{pct(media, 1)} médio", ""],
            [24, 10, 7, 13, 16, 30])))
        total = b.passivo + b.patrimonio
        linhas = [[f"<strong>{esc(l['nome'])}</strong>", num(l["valor"], 1), num(l["valor"] / total * 100, 1),
                   chip_indexador(l["idx"]), esc(l["rem"]), esc(l["prazo"])] for l in ps]
        linhas.append(["<strong>Patrimônio líquido</strong>", num(b.patrimonio, 1), num(b.patrimonio / total * 100, 1),
                       "—", "—", "dos sócios"])
        html(painel("Passivo e patrimônio · de onde o dinheiro veio", tabela(
            [("Posição", "l"), ("Valor", "r"), ("%", "r"), ("Indexador", "l"), ("Custo", "l"), ("Prazo", "l")],
            linhas, ["Total", num(total, 1), "100", "", "", ""], [24, 10, 7, 13, 16, 30])
            + '<p style="margin:10px 0 0;font-size:12px;color:#9AA4B2">Simplificado no 1º semestre: sem compulsório e sem calotes automáticos (calote só como evento).</p>'))
        venc = metricas.vencimentos_proximo_trimestre(b)
        ref = b.cdi + c.cfg.parametros.get("spread_credito_novo", 0.03)
        with st.container(border=True):
            html(f"""<p class="h" style="color:#F2A93B">Decisão do ALM neste trimestre</p>
            <p style="margin:6px 0 8px;line-height:1.5">Os clientes devolvem <span class="m">R$ {num(venc)} mi</span> neste trimestre.
            Reemprestar ou deixar em caixa? Taxa de referência para crédito novo: <span class="m">CDI + {pct(ref - b.cdi, 0)} = {pct(ref)}</span>.</p>""")
            if c.diretor and not c.encerrada:
                st.page_link(navegacao.pagina("operacoes"), label="Abrir a Central de operações", icon=":material/arrow_forward:")
