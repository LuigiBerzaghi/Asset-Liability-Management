"""L1 · Visão geral."""
import streamlit as st

from motor import metricas
from motor.formato import num, pct, sinal

from ..componentes import barra, cabecalho, esc, faixa_temporada, guarda, html, kpi, kpis, painel, titulo
from ..estado import ctx
from ..telas import TELAS, aberta
from ..tema import INDEXADOR


def _segmentos(partes: list[tuple[str, float, str]], total: float) -> str:
    out = []
    for rotulo, valor, cor in partes:
        if valor <= 1e-9:
            continue
        w = valor / total * 100
        txt = rotulo if w >= 9 else ""
        claro = cor in ("#2B3544", "#3A4453", "#5D6878")
        out.append(f'<div style="width:{w:.2f}%;background:{cor};padding:8px 6px;color:{"#E7EAF0" if claro else "#0B0E13"};'
                   f'white-space:nowrap;overflow:hidden">{esc(txt)}</div>')
    return ('<div class="m" style="display:flex;height:32px;border-radius:4px;overflow:hidden;font-size:11px;'
            'font-weight:600">' + "".join(out) + "</div>")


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
    itens = [
        kpi("Ativo total", num(b.ativo, 1), "o que o banco tem e emprestou"),
        kpi("Passivo", num(b.passivo, 1), "o que o banco deve a terceiros"),
        kpi("Patrimônio líquido", num(b.patrimonio, 1),
            f'<span style="color:#3CC48F">{sinal(b.patrimonio - pl0, 1)} desde o início ({num(pl0, 1)})</span>'
            if t else "o dinheiro dos sócios"),
    ]
    if res:
        extra = f" · calote −{num(res['perdas_credito'])}" if res["perdas_credito"] else ""
        itens.append(kpi(f"Lucro do T{t}", num(res["lucro"]),
                         f"margem {num(res['margem'])} · mercado {sinal(res['resultado_mercado'])}{extra}"))
        roe = metricas.roe_12m(lucros, pls)
        itens.append(kpi("Lucro acumulado", num(sum(lucros)),
                         f"em {len(lucros)} tri" + (f" · ROE 12m {pct(roe, 1)}" if roe is not None else "")))
    else:
        itens.append(kpi("Lucro esperado por tri", num(mp["margem"]), f"se o CDI ficar em {pct(b.cdi, 0)}"))
    liq = metricas.liquidez_imediata(b)
    comp = f"caixa {num(b.caixa, 1)}" + (f" + interbancária {num(b.interbancaria, 1)}" if b.interbancaria else "")
    itens.append(kpi("Liquidez imediata", num(liq, 1), f"{comp} · não é lucro",
                     cor="#FF8A8A" if liq < 0 else None))
    kpis(itens)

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
            <span style="font-size:13px;line-height:1.5">Os limites de risco (LCR, ΔEVE, ΔNII e alavancagem) aparecem na R5, junto com as telas de Liquidez e Risco.</span></div>""",
                         "border-style:dashed;background:#10141B"))
        else:
            html(painel("Limites · semáforo", '<p class="q">Em construção · entrega 3.</p>'))
        idx = metricas.por_indexador(b)
        a, p = idx["ativo"], idx["passivo"]
        corpo = f"""<div style="font-size:12px;color:#9AA4B2;margin-bottom:5px">Ativo · {num(b.ativo, 1)}</div>
        {_segmentos([(f"Pré {num(a['pre'], 1)}", a['pre'], INDEXADOR['pre'][1]), (f"CDI/Selic {num(a['cdi'], 1)}", a['cdi'], INDEXADOR['cdi'][1]),
                     (f"IPCA {num(a['ipca'], 1)}", a['ipca'], INDEXADOR['ipca'][1]), (f"Caixa {num(a['sem'], 1)}", max(a['sem'], 0), '#5D6878')], b.ativo)}
        <div style="font-size:12px;color:#9AA4B2;margin:12px 0 5px">Passivo + PL · {num(b.passivo + b.patrimonio, 1)}</div>
        {_segmentos([(f"CDI {num(p['cdi'], 1)}", p['cdi'], INDEXADOR['cdi'][1]), (f"Pré {num(p['pre'], 1)}", p['pre'], INDEXADOR['pre'][1]),
                     (f"IPCA {num(p['ipca'], 1)}", p['ipca'], INDEXADOR['ipca'][1]), ("Outras", p['sem'], '#5D6878'),
                     (f"PL {num(p['pl'], 1)}", p['pl'], '#2B3544')], b.passivo + b.patrimonio)}
        <p style="margin:10px 0 0;font-size:12px;color:#9AA4B2">Pré recebe taxa fixa; CDI acompanha os juros do mercado.</p>"""
        html(painel("Quem paga o quê · por indexador", corpo))

    if c.encerrada:
        html(painel("Esta reunião", "<p>A temporada acabou. Veja a retrospectiva na R12.</p>"))
        return
    anterior = c.cfg.reuniao(c.n - 1)
    novas = [tl.titulo for tl in TELAS
             if anterior and aberta(tl, c.nivel, c.n) and not aberta(tl, anterior["nivel"], c.n - 1)]
    dilemas = [c.cfg.eventos[e]["titulo"] for e in c.rot.get("dilemas", [])]
    corpo = f"""<div style="display:flex;flex-direction:column;gap:10px;font-size:13px;line-height:1.45">
    <div><span class="h" style="color:#5AA9FF">Aula</span><div>{esc(c.rot['aula'])}</div></div>
    {''.join(f'<div><span class="h" style="color:#F2A93B">Evento</span><div>{esc(d)}</div></div>' for d in dilemas)}
    {f'<div><span class="h" style="color:#3CC48F">Liberado hoje</span><div>{esc(", ".join(novas))}</div></div>' if novas else ''}</div>"""
    html(painel(f"Esta reunião · R{c.n}", corpo))
