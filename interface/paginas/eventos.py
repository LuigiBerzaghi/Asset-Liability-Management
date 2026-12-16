"""D1 · Eventos: o que chegou para o banco decidir."""
import streamlit as st

from motor import metricas, rodada
from motor.formato import num
from motor.simulacao import OPERACOES_SUPORTADAS

from ..componentes import LOCK_SVG, cabecalho, chip, esc, guarda, html, painel, tabela, titulo
from ..estado import ctx

COR_TIPO = {"dilema": "#F2A93B", "choque": "#B58CFF", "oportunidade": "#3CC48F", "aviso": "#3A4453", "decisão": "#5AA9FF"}


def tabela_impacto(b, op) -> str:
    ad = metricas.antes_depois(b, [op])
    if ad["erro"]:
        return f'<p style="color:#FF8A8A;margin:0">{esc(ad["erro"])}</p>'
    a, d = ad["antes"], ad["depois"]

    def cor(x, y, bom_subir=True):
        if abs(y - x) < 1e-6:
            return ""
        return "color:#3CC48F" if (y > x) == bom_subir else "color:#FF8A8A"

    linhas = [
        ["Margem em 12 meses", num(a["margem_12m"]), f'<span style="{cor(a["margem_12m"], d["margem_12m"])}">{num(d["margem_12m"])}</span>'],
        ["Liquidez imediata", num(a["liquidez"], 1), f'<span style="{cor(a["liquidez"], d["liquidez"])}">{num(d["liquidez"], 1)}</span>'],
        ["Empréstimos", num(a["emprestimos"], 1), num(d["emprestimos"], 1)],
    ]
    return tabela([("Se aceitarmos", "l"), ("Hoje", "r"), ("Depois", "r")], linhas, larguras=[52, 24, 24])


def _revelados(c) -> list[list[str]]:
    linhas = []
    for s in reversed(c.snaps):
        decisoes = {d["origem"]: d for d in s.get("decisoes", [])}
        for eid in s.get("eventos", []):
            ev = c.cfg.eventos.get(eid)
            if not ev:
                continue
            d = decisoes.get(f"evento:{eid}")
            fizemos = "—" if ev["tipo"] == "choque" else ("aceitamos" if d and d["aprovada"] else "recusamos" if d else "não levamos ao comitê")
            linhas.append([f'<span class="m">T{s["trimestre"]}</span>', esc(ev["origem"]), esc(ev["titulo"]),
                           chip(ev["tipo"], COR_TIPO.get(ev["tipo"], "#3A4453"), claro=ev["tipo"] == "aviso"), fizemos])
    return linhas


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "eventos"):
        return
    titulo("Eventos", "O que chegou para o banco decidir · pedidos da área comercial, relatórios internos e notícias",
           f'<span class="m">R{c.n}</span>' if not c.encerrada else "")
    if not c.encerrada and c.fase == "pronta" and not c.diretor:
        html(painel(f"R{c.n}", "<p style='margin:0;color:#C3CAD5'>Os eventos desta reunião aparecem quando ela começar.</p>"))
    elif not c.encerrada and c.fase == "fechada":
        html(painel(f"R{c.n} encerrada", "<p style='margin:0;color:#C3CAD5'>Os eventos do trimestre estão revelados abaixo e no Fechamento.</p>"))
    if not c.encerrada and (c.fase == "andamento" or (c.fase == "pronta" and c.diretor)):
        b = c.banco
        itens = [c.cfg.eventos[e] for e in c.rot.get("dilemas", [])]
        venc = metricas.vencimentos_proximo_trimestre(b)
        if venc > 0:
            itens.append({"id": "_vencimentos", "tipo": "decisão", "origem": "Relatório interno · tesouraria",
                          "titulo": f"Clientes devolvem R$ {num(venc)} mi neste trimestre",
                          "texto": "O dinheiro volta para o caixa. Reemprestar ou deixar parado? Caixa paga saques, mas não rende."})
        ocultos = len(c.rot.get("choques", [])) + (1 if c.rot.get("sorteio") else 0)
        esq, dir_ = st.columns([1, 1.8], gap="medium")
        with esq:
            rotulos = [f"{ev['titulo']}" for ev in itens]
            escolha = st.radio("Neste trimestre", range(len(itens)), format_func=lambda i: rotulos[i],
                               key="evento_sel") if itens else None
            if ocultos:
                html(f'<div style="border:1px dashed #2E3846;border-radius:5px;padding:12px;display:flex;gap:10px;align-items:center;color:#9AA4B2;font-size:12.5px;margin-top:8px">{LOCK_SVG}'
                     f'<span>{ocultos} evento{"s" if ocultos > 1 else ""} será{"ão" if ocultos > 1 else ""} revelado{"s" if ocultos > 1 else ""} no fechamento</span></div>')
        with dir_:
            if escolha is not None:
                ev = itens[escolha]
                with st.container(border=True):
                    html(f"""<div style="display:flex;flex-wrap:wrap;gap:8px">{chip(ev['origem'], '#F2A93B' if ev['tipo'] == 'dilema' else '#5AA9FF')}
                    {chip(ev['tipo'] + (' · chega antes da decisão' if ev['tipo'] == 'dilema' else ''), '#3A4453', claro=True)}</div>
                    <h2 style="margin:12px 0 6px;font-size:22px;font-weight:600;line-height:1.3;padding:0">{esc(ev['titulo'])}</h2>
                    <p style="margin:0 0 12px;line-height:1.55;color:#C3CAD5">{esc(ev.get('texto', ''))}</p>""")
                    prop = ev.get("proposta")
                    if prop and prop.get("tipo") in OPERACOES_SUPORTADAS:
                        html(tabela_impacto(b, prop))
                        st.caption("Se o comitê não decidir, o pedido expira no fechamento do trimestre.")
                        if c.diretor and c.fase == "andamento":
                            origem = f"evento:{ev['id']}"
                            ja = any(p["origem"] == origem for p in c.reuniao["propostas"])
                            if ja:
                                st.success("Já está na mesa do comitê.")
                            elif st.button("Levar ao comitê", type="primary"):
                                rodada.nova_proposta(c.reuniao, prop, origem=origem)
                                c.salvar_reuniao()
                                st.rerun()
                    elif ev["id"] == "_vencimentos" and c.diretor:
                        from .. import navegacao
                        st.page_link(navegacao.pagina("operacoes"), label="Propor um crédito na Central de operações",
                                     icon=":material/arrow_forward:")
    linhas = _revelados(c)
    if linhas:
        html(painel("Já revelados", tabela([("Tri", "l"), ("Origem", "l"), ("Evento", "l"), ("Tipo", "l"), ("O que fizemos", "l")],
                                            linhas, larguras=[7, 20, 41, 12, 20])))
