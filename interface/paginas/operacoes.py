"""D2 · Central de operações: o Trader monta a proposta e vê o impacto antes do comitê."""
import streamlit as st

from motor import rodada
from motor.formato import num

from ..componentes import cabecalho, esc, guarda, html, painel, tabela, titulo
from ..estado import ctx
from .eventos import tabela_impacto

CARDAPIO = [
    ("credito", "Conceder ou reemprestar crédito", 0, True),
    ("taxa_depositos", "Taxa paga aos depósitos", 0, True),
    ("interbancaria", "Aplicação interbancária", 1, True),
    ("lft", "Comprar ou vender LFT", 1, False),
    ("cdb_pre", "Captar CDB prefixado", 2, False),
    ("titulos", "LTN, NTN-F e NTN-B", 3, False),
    ("di", "DI futuro", 4, False),
]


def _concorrencia_vista(c) -> float:
    conc = c.banco.concorrencia
    for e in c.rot.get("dilemas", []):
        ef = c.cfg.eventos[e].get("efeito") or {}
        conc = ef.get("concorrencia_pct_cdi", conc)
    return conc


def _boleta_credito(c):
    b = c.banco
    nome = st.text_input("Cliente ou descrição", "Crédito novo")
    a, d = st.columns(2)
    valor = a.number_input("Valor (R$ mi)", min_value=0.5, max_value=200.0, step=0.5,
                           value=float(max(0.5, min(5.0, round(b.caixa * 2) / 2))))
    anos = d.select_slider("Prazo", options=[1, 2, 3, 4, 5], value=3, format_func=lambda x: f"{x} ano{'s' if x > 1 else ''}")
    tipo = st.radio("Taxa", ["Prefixada", "CDI + spread"], horizontal=True)
    if tipo == "Prefixada":
        taxa = st.number_input("Taxa ao ano (%)", min_value=1.0, max_value=60.0, step=0.25, value=17.0)
        idx = "pre"
    else:
        ref = c.cfg.parametros.get("spread_credito_novo", 0.03) * 100
        taxa = st.number_input("Spread sobre o CDI ao ano (%)", min_value=0.0, max_value=20.0, step=0.25, value=ref)
        idx = "cdi"
    st.caption("Parcelas trimestrais: juros mais uma fração igual do principal.")
    return {"tipo": "credito", "nome": nome, "valor": valor, "indexador": idx, "taxa": taxa / 100, "trimestres": anos * 4}


def _boleta_depositos(c):
    b = c.banco
    conc = _concorrencia_vista(c)
    pct_novo = st.select_slider("Quanto pagar aos depósitos", options=list(range(80, 125, 5)),
                                value=int(round(b.taxa_depositos * 100)), format_func=lambda x: f"{x}% do CDI")
    novo = pct_novo / 100
    custo = b.depositos * (novo - b.taxa_depositos) * b.cdi
    sens = c.cfg.parametros.get("sensibilidade_saque", 0.4)
    saque = sens * max(0.0, conc - novo)
    html(painel("O que muda", tabela([("Número", "l"), ("Valor", "r")], [
        ["Concorrência paga hoje", f"{num(conc * 100, 0)}% do CDI"],
        ["Custo extra em 12 meses", ("+" if custo >= 0 else "−") + num(abs(custo))],
        ["Saques esperados no trimestre", f"{num(saque * 100, 1)}% · R$ {num(b.depositos * saque, 1)} mi"],
    ], larguras=[60, 40])))
    st.caption("Decisão do nível 0 proposta no plano de telas; a confirmar no planejamento.")
    return {"tipo": "taxa_depositos", "pct_cdi": novo}


def _boleta_interbancaria(c):
    b = c.banco
    acao = st.radio("Ação", ["Aplicar", "Resgatar"], horizontal=True)
    limite = b.caixa if acao == "Aplicar" else b.interbancaria
    valor = st.number_input("Valor (R$ mi)", min_value=0.5, max_value=max(0.5, float(limite)), step=0.5,
                            value=float(max(0.5, min(6.0, round(limite)))))
    return {"tipo": "aplicar_interbancaria" if acao == "Aplicar" else "resgatar_interbancaria", "valor": valor}


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "operacoes"):
        return
    if c.encerrada:
        titulo("Central de operações", "A temporada acabou.")
        return
    if c.fase != "andamento":
        msg = (f"A R{c.n} ainda não começou. Comece a reunião no Painel do diretor para montar propostas."
               if c.fase == "pronta" else f"A R{c.n} foi encerrada. As propostas da próxima reunião entram depois de avançar.")
        titulo("Central de operações", msg)
        return
    titulo("Central de operações", "A equipe vê o impacto antes de votar; nada executa sem votação",
           f'<span class="m">{len(c.reuniao["propostas"])} proposta(s) na mesa da R{c.n}</span>')
    esq, dir_ = st.columns([1, 1.6], gap="medium")
    with esq:
        livres = [x for x in CARDAPIO if x[2] <= c.nivel and x[3]]
        escolha = st.radio("Instrumento", [x[0] for x in livres], format_func=lambda k: next(x[1] for x in CARDAPIO if x[0] == k))
        trancados = [x for x in CARDAPIO if x[2] > c.nivel or not x[3]]
        if trancados:
            itens = "".join(
                f'<div style="display:flex;justify-content:space-between;padding:6px 0;color:#7F8A99;font-size:12.5px"><span>{esc(n)}</span>'
                f'<span class="m">nível {nv}{"" if nv > c.nivel else " · em construção"}</span></div>' for _, n, nv, _ in trancados)
            html(painel("Ainda fora do cardápio", itens, "background:#10141B;border-style:dashed"))
    with dir_:
        with st.container(border=True):
            html('<p class="h" style="margin-bottom:6px">Nova proposta · boleta</p>')
            if escolha == "credito":
                op = _boleta_credito(c)
            elif escolha == "taxa_depositos":
                op = _boleta_depositos(c)
            else:
                op = _boleta_interbancaria(c)
            objetivo = st.text_area("Objetivo (por que fazer?)", height=80)
            html(tabela_impacto(c.banco, op))
            if st.button("Enviar ao comitê", type="primary"):
                p = rodada.nova_proposta(c.reuniao, op, origem="operacoes")
                p["justificativa"] = objetivo
                c.salvar_reuniao()
                st.success(f"Proposta enviada: {p['descricao']}.")

    if c.reuniao["propostas"]:
        html('<p class="h" style="margin:18px 0 8px">Na mesa do comitê</p>')
        for p in list(c.reuniao["propostas"]):
            a, d = st.columns([6, 1], vertical_alignment="center")
            origem = "evento" if p["origem"].startswith("evento:") else "Central de operações"
            a.markdown(f"**{p['descricao']}**  \n<span style='color:#9AA4B2;font-size:12px'>{origem} · {p['proponente']}</span>",
                       unsafe_allow_html=True)
            if d.button("Remover", key=f"rm_{p['id']}"):
                c.reuniao["propostas"] = [x for x in c.reuniao["propostas"] if x["id"] != p["id"]]
                c.salvar_reuniao()
                st.rerun()
