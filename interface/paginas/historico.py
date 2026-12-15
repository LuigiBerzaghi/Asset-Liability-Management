"""M1 · Histórico de decisões."""
import streamlit as st

from motor import rodada

from ..componentes import cabecalho, chip, esc, guarda, html, kpi, kpis, painel, tabela, titulo
from ..estado import ctx
from .fechamento import COR_AVAL


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "historico"):
        return
    titulo("Histórico de decisões", "O que decidimos, por quê, o que esperávamos e o que aconteceu · base da retrospectiva da R12")
    todas = rodada.historico(c.arm)
    if not todas:
        html('<div class="pn"><p style="margin:0;color:#C3CAD5">Nenhuma decisão registrada ainda. A primeira entra no fechamento da R1.</p></div>')
        return
    aprov = [d for d in todas if d["aprovada"]]
    avaliadas = [d for d in todas if d.get("avaliacao")]
    boas = [d for d in avaliadas if d["avaliacao"] in ("melhor", "como esperado")]
    kpis([
        kpi("Decisões registradas", str(len(todas)), f"em {c.trimestre} trimestre{'s' if c.trimestre != 1 else ''}"),
        kpi("Executadas", str(len(aprov)), "aprovadas na votação"),
        kpi("Saíram como esperado", f"{len(boas)} de {len(avaliadas)}" if avaliadas else "—", "avaliadas no fechamento"),
    ])
    filtro = st.segmented_control("Mostrar", ["Todas", "Executadas", "Não executadas"], default="Todas")
    if filtro == "Executadas":
        todas = aprov
    elif filtro == "Não executadas":
        todas = [d for d in todas if not d["aprovada"]]
    linhas = []
    for d in todas:
        aval = d.get("avaliacao")
        linhas.append([
            f'<span class="m">T{d["trimestre"]}</span>', esc(d["descricao"]), esc(d.get("proponente", "")),
            esc(d.get("justificativa") or "—"), esc(d.get("esperado") or "—"), esc(d["aconteceu"]),
            chip(aval, COR_AVAL.get(aval, "#3A4453")) if aval else ("<span class='q'>executada</span>" if d["aprovada"] else "<span class='q'>não executada</span>"),
        ])
    html(painel("Decisões", tabela([("Tri", "l"), ("Decisão", "l"), ("Proposta por", "l"), ("Justificativa", "l"),
                                    ("Esperado", "l"), ("Aconteceu", "l"), ("Avaliação", "l")], linhas,
                                   larguras=[6, 22, 11, 17, 15, 18, 11])
                + '<p style="margin:10px 0 0;font-size:12px;color:#9AA4B2">Sem nota: as 5 perguntas guiam a revisão de cada linha.</p>'))
