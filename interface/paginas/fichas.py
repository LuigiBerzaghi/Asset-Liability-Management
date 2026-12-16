"""M2 · Fichas das reuniões: o resumo de cada reunião para quem faltou."""
import streamlit as st

from motor.formato import num, pct, sinal

from .. import navegacao
from ..componentes import cabecalho, chip, esc, guarda, html, painel, titulo
from ..estado import ano_tri, ctx, data_br


def _ficha(c, s, anterior) -> str:
    n = s["trimestre"]
    res = s.get("resultado") or {}
    eventos = []
    for eid in s.get("dilemas", []):
        ev = c.cfg.eventos.get(eid)
        if ev:
            eventos.append(f'{chip("decisão", "#F2A93B")} {esc(ev["titulo"])}')
    for eid in s.get("choques", []):
        ev = c.cfg.eventos.get(eid)
        if ev:
            eventos.append(f'{chip("choque", "#B58CFF")} {esc(ev["titulo"])}')
    decisoes = []
    for d in s.get("decisoes", []):
        cor, palavra = ("#3CC48F", "aprovada") if d.get("aprovada") else ("#3A4453", "recusada")
        decisoes.append(f'<li><strong>{esc(d["descricao"])}</strong> {chip(palavra, cor, claro=not d.get("aprovada"))}'
                        f' <span class="q">{d.get("votos_sim", 0)} × {d.get("votos_nao", 0)}</span><br>'
                        f'<span class="q">por quê:</span> {esc(d.get("justificativa") or "—")} · '
                        f'<span class="q">aconteceu:</span> {esc(d.get("aconteceu") or "—")}</li>')
    pl_ant = anterior["banco"]["patrimonio"] if anterior else s["banco"]["patrimonio"]
    data = data_br(s.get("data"))
    cab = (f'<div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;align-items:baseline">'
           f'<strong style="font-size:18px">R{n} · {ano_tri(n)}{" · " + esc(data) if data else ""}</strong>'
           f'<span class="m q">CDI {pct(s.get("cdi", 0))} · {esc(s.get("copom") or "")}</span></div>')
    corpo = f"""{cab}
    <p style="margin:8px 0 0"><span class="h" style="color:#5AA9FF">Aula</span><br>{esc(s.get("aula") or "—")}</p>
    <p style="margin:10px 0 4px"><span class="h" style="color:#F2A93B">Eventos</span></p>
    <div style="display:flex;flex-direction:column;gap:6px;font-size:13px">{"".join(f"<div>{e}</div>" for e in eventos) or "<span class='q'>nenhum</span>"}</div>
    <p style="margin:10px 0 4px"><span class="h">Decisões</span></p>
    <ul style="margin:0;padding-left:18px;font-size:13px;line-height:1.55">{"".join(decisoes) or "<li class='q'>Nenhuma proposta votada.</li>"}</ul>
    <div class="m" style="display:flex;flex-wrap:wrap;gap:18px;margin-top:12px;font-size:13px">
    <span><span class="q">Lucro</span> {num(res.get("lucro", 0))}</span>
    <span><span class="q">Margem</span> {num(res.get("margem", 0))}</span>
    <span><span class="q">PL</span> {num(s["banco"]["patrimonio"], 1)} ({sinal(s["banco"]["patrimonio"] - pl_ant, 1)})</span>
    <span><span class="q">Saques</span> {num(res.get("saques_pct", 0) * 100, 1)}%</span></div>"""
    return f'<div class="pn" style="margin-bottom:12px">{corpo}</div>'


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "fichas"):
        return
    titulo("Fichas das reuniões", "Perdeu uma reunião? Aqui está o que foi decidido e o que aconteceu")
    if not c.encerrada and c.fase == "pronta":
        data = data_br(c.rot.get("data"))
        html(painel("Próxima reunião", f'<p style="margin:0;font-size:18px;font-weight:600">R{c.n}{" · " + esc(data) if data else ""}</p>'))
    fechados = [s for s in c.snaps if s["trimestre"] > 0]
    if not fechados:
        html('<div class="pn"><p style="margin:0;color:#C3CAD5">A primeira ficha aparece quando a R1 terminar.</p></div>')
        return
    ant = {s["trimestre"]: s for s in c.snaps}
    for s in reversed(fechados):
        html(_ficha(c, s, ant.get(s["trimestre"] - 1)))
    st.page_link(navegacao.pagina("historico"), label="Ver todas as decisões no Histórico", icon=":material/history:")
