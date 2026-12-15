"""D4 · Fechamento do trimestre: o que aconteceu depois."""
import streamlit as st

from motor import metricas
from motor.formato import num, pct, sinal
from motor.modelos import Banco

from .. import navegacao
from ..componentes import cabecalho, chip, esc, guarda, html, painel, tabela, titulo
from ..estado import ano_tri, ctx

AVALIACOES = ["—", "melhor", "como esperado", "parcial", "pior"]
COR_AVAL = {"melhor": "#3CC48F", "como esperado": "#3CC48F", "parcial": "#F2A93B", "pior": "#FF8A8A"}


def _card(rotulo, cor_rotulo, titulo_, sub, etiqueta=None, cor_etiqueta="#3A4453") -> str:
    tag = chip(etiqueta, cor_etiqueta, claro=cor_etiqueta == "#3A4453") if etiqueta else ""
    return (f'<div class="pn" style="display:flex;flex-direction:column;gap:8px"><div style="display:flex;justify-content:space-between;gap:8px">'
            f'<p class="h" style="color:{cor_rotulo}">{esc(rotulo)}</p>{tag}</div><strong style="font-size:15px">{esc(titulo_)}</strong>'
            f'<span style="font-size:12.5px;color:#9AA4B2">{esc(sub)}</span></div>')


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "fechamento"):
        return
    t = c.trimestre
    if t == 0:
        titulo("Fechamento do trimestre", "Nenhum trimestre fechado ainda. O primeiro fechamento acontece no fim da R1.")
        return
    s, ant = c.ultimo, c.snaps[-2]
    r = s["resultado"]
    b0, b1 = Banco.from_dict(ant["banco"]), c.banco
    titulo(f"Fechamento do T{t}", f"R{t} · {ano_tri(t)} · o que aconteceu depois?",
           f'<span class="m" style="color:#3CC48F;border:1px solid #1F4A3A;border-radius:3px;padding:5px 10px">ESTADO DO T{t} SALVO</span>')

    cards = []
    focus = s.get("focus") or {}
    if s.get("nivel", 0) >= 1 and "cdi_esperado" in focus:
        surpresa = abs(s["cdi"] - focus["cdi_esperado"]) > 1e-9
        cards.append(_card("Copom", "#5AA9FF", s.get("copom") or f"CDI em {pct(s['cdi'])}",
                           f"Focus esperava CDI de {pct(focus['cdi_esperado'])}",
                           "surpresa" if surpresa else "sem surpresa", "#F2A93B" if surpresa else "#3CC48F"))
    else:
        cards.append(_card("Juros", "#5AA9FF", s.get("copom") or f"CDI em {pct(s['cdi'])}",
                           f"CDI do trimestre: {pct(s['cdi'])}"))
    for eid in s.get("choques", []):
        ev = c.cfg.eventos.get(eid, {})
        cards.append(_card(ev.get("origem", "Evento"), "#B58CFF", ev.get("titulo", eid), ev.get("texto", ""), "choque", "#B58CFF"))
    if r["saques"] > 0.0005:
        cards.append(_card("Relatório interno", "#B58CFF", f"Saques de R$ {num(r['saques'])} mi ({pct(r['saques_pct'], 1)} dos depósitos)",
                           f"Concorrência pagando {num(b1.concorrencia * 100, 0)}% do CDI; nós, {num(b1.taxa_depositos * 100, 0)}%"))
    html('<div class="kpis" style="grid-template-columns:repeat(auto-fit,minmax(260px,1fr))">' + "".join(cards) + "</div>")
    for a in r.get("alertas", []):
        st.warning(a)

    esq, dir_ = st.columns([1.6, 1])
    with esq:
        lucro_ant = (ant.get("resultado") or {}).get("lucro")
        linhas = [
            ["<strong>Patrimônio líquido</strong>", num(b0.patrimonio), num(b1.patrimonio), f"{sinal(r['lucro'])} de lucro"],
            ["<strong>Lucro do trimestre</strong>", num(lucro_ant) if lucro_ant is not None else "—", num(r["lucro"]),
             f"margem {num(r['margem'])} · mercado {sinal(r['resultado_mercado'])}"],
            ["<strong>Liquidez imediata</strong>", num(metricas.liquidez_imediata(b0), 1), num(metricas.liquidez_imediata(b1), 1),
             f"entraram {num(r['amortizacoes'])} de parcelas" + (f"; saíram {num(r['saques'])} em saques" if r["saques"] > 0.0005 else "")],
            ["<strong>Empréstimos</strong>", num(b0.total_emprestimos, 1), num(b1.total_emprestimos, 1), "parcelas devolvidas e créditos novos"],
            ["<strong>Depósitos</strong>", num(b0.depositos, 1), num(b1.depositos, 1), "juros somados ao saldo, menos saques"],
            ["<strong>Alavancagem</strong>", pct(metricas.alavancagem(b0), 1), pct(metricas.alavancagem(b1), 1), "patrimônio ÷ ativo"],
        ]
        html(painel("O banco antes e depois", tabela([("Número", "l"), (f"Fim do T{t - 1}", "r"), (f"Fim do T{t}", "r"), ("Leitura", "l")],
                                                       linhas, larguras=[26, 15, 15, 44])))
    with dir_:
        corpo = f"""<div style="display:flex;flex-direction:column;gap:10px;font-size:13px">
        <div style="display:flex;justify-content:space-between"><span>Margem financeira</span><span class="m">{num(r['margem'])}</span></div>
        <div style="display:flex;justify-content:space-between"><span>Resultado de mercado</span><span class="m">{sinal(r['resultado_mercado'])}</span></div>
        <div style="display:flex;justify-content:space-between"><span>Perdas de crédito</span><span class="m" style="color:{'#FF8A8A' if r['perdas_credito'] else '#E7EAF0'}">{'−' + num(r['perdas_credito']) if r['perdas_credito'] > 0.0005 else num(0)}</span></div>
        <div style="display:flex;justify-content:space-between;border-top:1px solid #2A3341;padding-top:8px;font-weight:600"><span>Lucro do trimestre</span><span class="m">{num(r['lucro'])}</span></div></div>"""
        html(painel(f"Resultado do T{t}", corpo))

    decs = s.get("decisoes", [])
    if decs:
        html('<p class="h" style="margin:16px 0 8px">Esperado × aconteceu</p>')
        for i, d in enumerate(decs):
            with st.container(border=True):
                a, b_, e = st.columns([2.2, 2.2, 1.2], vertical_alignment="center")
                situacao = chip("executada", "#3CC48F") if d["aprovada"] else chip("não executada", "#3A4453", claro=True)
                a.markdown(f"**{d['descricao']}**  \n{situacao} <span class='m' style='color:#9AA4B2;font-size:12px'>votos {d['votos_sim']} × {d['votos_nao']}</span>",
                           unsafe_allow_html=True)
                b_.markdown(f"<span style='color:#9AA4B2;font-size:12px'>Esperávamos</span><br>{esc(d.get('esperado') or '—')}<br>"
                            f"<span style='color:#9AA4B2;font-size:12px'>Aconteceu</span><br>{esc(d['aconteceu'])}", unsafe_allow_html=True)
                atual = d.get("avaliacao") or "—"
                if c.diretor:
                    nova = e.selectbox("Avaliação", AVALIACOES, index=AVALIACOES.index(atual), key=f"aval_{t}_{i}")
                    if nova != atual:
                        d["avaliacao"] = None if nova == "—" else nova
                        c.arm.atualizar_trimestre(t, s)
                        st.rerun()
                elif atual != "—":
                    e.markdown(chip(atual, COR_AVAL.get(atual, "#3A4453")), unsafe_allow_html=True)

    rot = c.cfg.reuniao(t) or {}
    if rot.get("dor"):
        html(f'<div class="destaque" style="margin-top:12px"><p class="h" style="color:#F2A93B">Para fechar a reunião</p>'
             f'<p style="margin:8px 0 0;font-size:20px;font-weight:600">{esc(rot.get("pergunta", "O que a gente precisaria ter?"))}</p></div>')
    if not c.encerrada:
        st.page_link(navegacao.pagina("visao"), label=f"Ir para a R{c.n}", icon=":material/arrow_forward:")
