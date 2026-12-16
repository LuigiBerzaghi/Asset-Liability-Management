"""L1 · Visão geral."""
import streamlit as st

from motor import metricas, temporada
from motor.formato import num, pct, sinal

from ..componentes import barra, cabecalho, esc, faixa_temporada, guarda, html, painel, titulo
from .. import navegacao
from ..estado import data_br, ctx
from ..telas import POR_CHAVE, TELAS, reuniao_que_abre


CORES = {
    "liquidez": ("#5AA9FF", "#042C53"), "emprestimos": ("#1D9E75", "#04342C"), "titulos": ("#5DCAA5", "#04342C"),
    "depositos": ("#D85A30", "#4A1B0C"), "outras": ("#993C1D", "#FAECE7"), "pl": ("#7F77DD", "#EEEDFE"),
    "emergencia": ("#FF8A8A", "#3B0B0B"),
}


def _barra_balanco(partes: list[tuple[str, str, str, float]], total: float) -> str:
    """partes = [(chave, rótulo, ícone, valor)]. Barra empilhada + valores alinhados embaixo."""
    segs, subs = [], []
    for chave, rotulo, icone, valor in partes:
        if valor <= 1e-9:
            continue
        w = valor / total * 100
        fundo, texto = CORES[chave]
        ic = f'<i class="ti ti-{icone}" aria-hidden="true"></i>' if icone and w >= 7 else ""
        nome = esc(rotulo) if w >= 30 else ""
        segs.append(f'<div class="bal-seg" style="flex:{w:.3f};background:{fundo};color:{texto}">{ic}{nome}</div>')
        val = num(valor, 1) if w >= 6 else ""
        subs.append(f'<div style="flex:{w:.3f};color:{fundo}">{val}</div>')
    return f'<div class="bal-row">{"".join(segs)}</div><div class="bal-sub">{"".join(subs)}</div>'


def _legenda(itens: list[tuple[str, str]]) -> str:
    return '<div class="bal-leg">' + "".join(
        f'<span><i class="d" style="background:{CORES[k][0]}"></i>{t}</span>' for k, t in itens) + "</div>"


def balanca(b, pl0: float, t: int) -> str:
    """Bloco principal da Visão geral: os dois lados do balanço, com títulos e legenda."""
    liq = metricas.liquidez_imediata(b)
    emp = sum(e.saldo for e in b.emprestimos)
    tit = sum(x.valor for x in b.titulos)
    nome_liq = "Caixa + interbancária" if b.interbancaria > 1e-9 else "Caixa"
    cor_liq = "#FF8A8A" if liq < 0 else CORES["liquidez"][0]
    ativo = _barra_balanco([("liquidez", "Caixa", "droplet", max(liq, 0)), ("emprestimos", "Empréstimos", "building-bank", emp),
                            ("titulos", "Títulos", "file-certificate", tit)], b.ativo)
    total_p = b.passivo + b.patrimonio
    passivo = _barra_balanco([("depositos", "Depósitos", "receipt", b.depositos),
                              ("outras", "Outras", "", b.outras_obrigacoes),
                              ("emergencia", "Emergência", "alert-triangle", b.emergencia),
                              ("pl", "PL", "users", max(b.patrimonio, 0))], total_p)
    delta_pl = f" ({sinal(b.patrimonio - pl0, 1)} desde o início)" if t else ""
    return f"""<div class="pn" style="border-color:#3A4658">
    <div class="bal-tit"><b style="color:#3CC48F">Ativos</b><span class="bal-tag">o que o banco tem</span><span class="v" style="color:#3CC48F">{num(b.ativo, 1)}</span></div>
    {ativo}
    {_legenda([("liquidez", f'<span style="color:{cor_liq};font-weight:600">{nome_liq} = liquidez {num(liq, 1)}</span> · dá pra usar hoje, não é lucro'),
               ("emprestimos", "Empréstimos"), ("titulos", "Títulos")])}
    <div style="border-top:1px solid #2A3341;margin:14px 0 12px"></div>
    <div class="bal-tit"><b style="color:#F0997B">Passivos + PL</b><span class="bal-tag">de onde veio o dinheiro</span><span class="v" style="color:#F0997B">{num(total_p, 1)}</span></div>
    {passivo}
    {_legenda([("depositos", f"Passivo {num(b.passivo, 1)}: o que o banco deve (depósitos {num(b.depositos, 1)} + outras {num(b.outras_obrigacoes, 1)})"),
               ("pl", f"PL {num(b.patrimonio, 1)}: dinheiro dos sócios{delta_pl}")]
              + ([("emergencia", f"Linha de emergência {num(b.emergencia, 1)}: faltou caixa, custa CDI + 4%")] if b.emergencia > 1e-9 else []))}
    <p style="margin:10px 0 0;font-size:12px;color:#9AA4B2;text-align:center">Os dois lados sempre fecham: {num(b.ativo, 1)} = {num(b.passivo, 1)} + {num(b.patrimonio, 1)}</p>
    </div>"""


def linha_kpi(rotulo: str, valor: str, sub: str, cor: str = "#3CC48F") -> str:
    return (f'<div class="pn linha-kpi"><div><p class="h" style="margin:0 0 2px">{esc(rotulo)}</p>'
            f'<div class="kpi-s" style="margin:0">{sub}</div></div><div class="kpi-v" style="color:{cor}">{valor}</div></div>')


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "visao"):
        return
    b, t = c.banco, c.trimestre
    sub = ("Abertura · o banco que vocês recebem hoje" if t == 0
           else f"Fechamento do T{t} · retrato antes das decisões da R{c.n}" if not c.encerrada
           else f"Fechamento do T{t} · temporada encerrada")
    titulo("Visão geral do banco", sub, "Valores em R$ milhões")

    if t == 0:
        html("""<div class="destaque" style="margin-bottom:12px"><p class="h" style="color:#F2A93B">Reunião 1 · abertura</p>
        <p style="margin:6px 0 0;font-size:24px;font-weight:600;line-height:1.3">Vocês são o novo comitê de ALM deste banco.</p>
        <p style="margin:8px 0 0;color:#C3CAD5;line-height:1.5;max-width:720px">Pegamos dinheiro emprestado de quem deposita e emprestamos para quem precisa.
        Cada trimestre é uma reunião; daqui a 12 reuniões, o banco terá vivido 3 anos.</p></div>""")

    faixa_temporada(c)

    res = c.ultimo.get("resultado")
    lucros = [s["resultado"]["lucro"] for s in c.snaps if s.get("resultado")]
    pls = [s["banco"]["patrimonio"] for s in c.snaps]
    pl0 = pls[0]
    mp = metricas.margem_prevista(b)
    html(balanca(b, pl0, t))
    if res:
        extra = f" · calote −{num(res['perdas_credito'])}" if res["perdas_credito"] else ""
        roe = metricas.roe_12m(lucros, pls)
        cor = "#3CC48F" if res["lucro"] >= 0 else "#FF8A8A"
        html('<div class="kpis2">' + linha_kpi(f"Lucro do T{t}", num(res["lucro"]),
             f"margem {num(res['margem'])} · mercado {sinal(res['resultado_mercado'])}{extra}", cor)
             + linha_kpi("Lucro acumulado", num(sum(lucros)),
                         f"em {len(lucros)} tri" + (f" · ROE 12m {pct(roe, 1)}" if roe is not None else "")) + "</div>")
    else:
        html('<div class="kpis2">' + linha_kpi("Lucro esperado por tri", num(mp["margem"]), f"se o CDI ficar em {pct(b.cdi, 0)}") + "</div>")

    col1, col2 = st.columns(2)
    sp = metricas.spread(b)
    with col1:
        receitas = sum(mp["receitas"].values()) * 4
        despesas = sum(mp["despesas"].values()) * 4
        corpo = f"""<div style="display:flex;flex-direction:column;gap:12px">
        <div><div style="display:flex;justify-content:space-between;font-size:12.5px"><span>Recebemos dos empréstimos (média)</span><span class="m">{pct(sp['recebe'], 1)} a.a.</span></div>
        <div style="margin-top:5px">{barra(sp['recebe'] / 0.25, '#F2A93B', altura=14)}</div></div>
        <div><div style="display:flex;justify-content:space-between;font-size:12.5px"><span>Pagamos aos depósitos ({num(b.taxa_depositos * 100, 0)}% do CDI)</span><span class="m">{pct(sp['paga'], 1)} a.a.</span></div>
        <div style="margin-top:5px">{barra(sp['paga'] / 0.25, '#5AA9FF', altura=14)}</div></div>
        <div style="display:flex;justify-content:space-between;align-items:baseline;border-top:1px solid #2A3341;padding-top:10px">
        <span style="font-weight:600">Spread</span><span class="m" style="font-size:20px;color:#3CC48F">{num(sp['spread'] * 100, 1)} p.p.</span></div>
        <table class="t"><thead><tr><th>Próximos 12 meses, às taxas de hoje</th><th class="r">R$ mi</th></tr></thead><tbody>
        <tr><td>Juros recebidos</td><td class="r m">+{num(receitas)}</td></tr>
        <tr><td>Juros dos depósitos</td><td class="r m">−{num(despesas)}</td></tr>
        <tr><td>Custo fixo do banco</td><td class="r m">−{num(mp['custos'] * 4)}</td></tr></tbody>
        <tfoot><tr><td>Margem financeira · ROE {pct(mp['margem'] * 4 / b.patrimonio, 0)}</td><td class="r m" style="color:#3CC48F">{num(mp['margem'] * 4)}</td></tr></tfoot></table></div>"""
        html(painel("Como o banco ganha dinheiro: o spread", corpo))
    with col2:
        if c.nivel < 2:
            html(painel("Limites · semáforo", """<div style="display:flex;gap:12px;align-items:center;color:#9AA4B2;padding:20px 0">
            <span style="font-size:13px;line-height:1.5">Os limites de risco (LCR, ΔEVE, ΔNII e alavancagem) aparecem na {quando}, junto com as telas de Liquidez e Risco.</span></div>""".replace("{quando}", reuniao_que_abre(POR_CHAVE["liquidez"], c.cfg)),
                         "border-style:dashed;background:#10141B"))
        else:
            html(painel("Limites · semáforo", '<p class="q">Em construção · entrega 3.</p>'))

    if c.encerrada:
        html(painel("Temporada", "<p>A temporada acabou. As fichas e o histórico guardam tudo o que aconteceu.</p>"))
        return
    if c.fase == "pronta":
        data = data_br(c.rot.get("data"))
        corpo = (f'<p style="margin:0;font-size:18px;font-weight:600">R{c.n}{" · " + esc(data) if data else ""}</p>'
                 f'<p style="margin:6px 0 0;color:#C3CAD5;font-size:13px">'
                 + (f"Perdeu a R{c.n - 1}? A ficha dela está em Fichas das reuniões." if c.n > 1 else "A temporada começa na R1.")
                 + "</p>")
        html(painel("Próxima reunião", corpo))
        if c.n > 1:
            st.page_link(navegacao.pagina("fichas"), label=f"Ler a ficha da R{c.n - 1}", icon=":material/description:")
        return
    if c.fase == "fechada":
        html(painel(f"R{c.n} encerrada", f'<p style="margin:0;color:#C3CAD5;font-size:13px">O trimestre rodou. O que aconteceu está no Fechamento do T{c.n}.</p>'))
        st.page_link(navegacao.pagina("fechamento"), label=f"Ver o fechamento do T{c.n}", icon=":material/insights:")
        return
    nov = temporada.novidade(c.cfg.reunioes, c.n) if c.est.get("novidade_liberada") else None
    novas = []
    if nov:
        novas = [tl.titulo for tl in TELAS if tl.nivel is not None and nov["de"] < tl.nivel <= nov["ate"]] + nov["operacoes"]
    dilemas = [c.cfg.eventos[e]["titulo"] for e in c.rot.get("dilemas", []) if e in c.cfg.eventos]
    corpo = f"""<div style="display:flex;flex-direction:column;gap:10px;font-size:13px;line-height:1.45">
    <div><span class="h" style="color:#5AA9FF">Aula</span><div>{esc(c.rot['aula'])}</div></div>
    {''.join(f'<div><span class="h" style="color:#F2A93B">Evento</span><div>{esc(d)}</div></div>' for d in dilemas)}
    {f'<div><span class="h" style="color:#3CC48F">Liberado hoje</span><div>{esc(", ".join(novas))}</div></div>' if novas else ''}</div>"""
    html(painel(f"Esta reunião · R{c.n} · ao vivo", corpo))
