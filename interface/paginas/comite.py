"""D3 · Comitê da semana: a tela projetada durante o jogo."""
from datetime import datetime, timezone

import streamlit as st

from motor import metricas, rodada, temporada
from motor.formato import num, sinal
from motor.simulacao import OPERACOES_SUPORTADAS

from .. import navegacao
from ..componentes import acao, aviso_pendente, cabecalho, chip, esc, guarda, html, painel, tabela, titulo
from ..estado import ctx

# R1 a R4: sem cargos, guiada pelas 5 perguntas para o grupo todo
PAUTA_GRUPO = [
    ("Abertura e aula", None, "abertura"),
    ("O que está acontecendo?", 5, "cenario"),
    ("Pedido do trimestre", 2, "pedidos"),
    ("Qual é o problema e por quê?", 7, "problema"),
    ("Quais alternativas existem?", 8, "alternativas"),
    ("Qual o risco de cada uma?", 5, "risco"),
    ("Discussão livre", 7, "discussao"),
    ("Votação", 3, "votacao"),
    ("O que aconteceu depois?", 8, "revelar"),
]
# R5 em diante: os 9 passos com cargos
PAUTA_CARGOS = [
    ("Abertura e aula", None, "abertura"),
    ("1 · Macro: Focus", 5, "cenario"),
    ("2 · Evento-dilema", 2, "pedidos"),
    ("3 · ALM: qual é o problema", 7, "problema"),
    ("4 · Risco: folga nos limites", 1, "risco"),
    ("5 · Trader: propostas", 8, "alternativas"),
    ("6 · Risco: avaliação", 5, "risco"),
    ("7 · Discussão livre", 7, "discussao"),
    ("8 · Votação", 3, "votacao"),
    ("9 · Revelação", 8, "revelar"),
]


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@st.fragment(run_every=1)
def _cronometro(inicio: str | None, minutos: int | None):
    if not inicio:
        html('<span class="m" style="font-size:22px;color:#9AA4B2">--:--</span>')
        return
    seg = int((datetime.now(timezone.utc) - datetime.fromisoformat(inicio)).total_seconds())
    cor = "#F2A93B" if not minutos or seg <= minutos * 60 else "#FF8A8A"
    html(f'<span class="m" style="font-size:22px;color:{cor}">{seg // 60:02d}:{seg % 60:02d}</span>')


def _mesa(c, mostrar_risco: bool = False) -> None:
    props = c.reuniao["propostas"]
    if not props:
        html('<p class="q" style="margin:0">Nenhuma proposta na mesa. Não fazer nada também é uma alternativa.</p>')
        return
    linhas = []
    for p in props:
        ad = metricas.antes_depois(c.banco, [p["op"]])
        if ad["erro"]:
            linhas.append([esc(p["descricao"]), f'<span style="color:#FF8A8A">{esc(ad["erro"])}</span>', "", ""])
            continue
        dm = ad["depois"]["margem_12m"] - ad["antes"]["margem_12m"]
        dl = ad["depois"]["liquidez"] - ad["antes"]["liquidez"]
        cor_l = "#FF8A8A" if dl < 0 else "#3CC48F" if dl > 0 else ""
        linhas.append([f"<strong>{esc(p['descricao'])}</strong>", sinal(dm),
                       f'<span style="color:{cor_l}">{sinal(dl, 1)}</span>', num(ad["depois"]["liquidez"], 1)])
    linhas.append(["<span class='q'>Não fazer</span>", "0,00", "0,0", num(metricas.liquidez_imediata(c.banco), 1)])
    html(tabela([("Proposta", "l"), ("Margem 12m", "r"), ("Liquidez", "r"), ("Liquidez depois", "r")], linhas,
                larguras=[52, 16, 14, 18]))
    if mostrar_risco:
        st.caption("Liquidez não é lucro: uma proposta pode aumentar a margem e deixar o banco sem caixa para saques.")


def _notas(c, chave: str, rotulo: str) -> None:
    atual = c.reuniao["notas"].get(chave, "")
    novo = st.text_area(rotulo, value=atual, key=f"nota_{c.n}_{chave}", height=90)
    if novo != atual:
        c.reuniao["notas"][chave] = novo
        c.salvar_reuniao()


def _etapa(c, tipo: str) -> None:
    b, rot = c.banco, c.rot
    if tipo == "abertura":
        if rot.get("abertura"):
            html(f'<div class="destaque"><p class="h" style="color:#F2A93B">O problema do dia</p>'
                 f'<p style="margin:8px 0 0;font-size:20px;font-weight:600;line-height:1.35">{esc(rot["abertura"])}</p></div>')
        if c.trimestre == 0:
            html('<div class="destaque"><p class="h" style="color:#F2A93B">História de abertura</p><p style="margin:8px 0 0;font-size:18px;font-weight:600">'
                 'Vocês são o novo comitê de ALM deste banco. A partir de hoje, as decisões são de vocês.</p></div>')
        else:
            decs = c.ultimo.get("decisoes", [])
            corpo = "".join(f'<div style="margin-bottom:8px"><strong>{esc(d["descricao"])}</strong><br>'
                            f'<span class="q">esperávamos:</span> {esc(d.get("esperado") or "—")} · '
                            f'<span class="q">aconteceu:</span> {esc(d["aconteceu"])}</div>' for d in decs) or "<p class='q'>Nenhuma decisão na reunião anterior.</p>"
            html(painel(f"Revisão da R{c.trimestre} · quem lembra o que decidimos e por quê?", corpo))
        html(painel("Aula de hoje", f'<p style="margin:0;font-size:16px">{esc(rot["aula"])}</p>'))
        _novidade(c)
    elif tipo == "cenario":
        txt = f"CDI em {num(b.cdi * 100)}% no último trimestre."
        if c.nivel >= 1 and rot.get("focus"):
            txt += f" Focus: {rot['focus']['texto']}."
        html(painel("O que está acontecendo?", f'<p style="margin:0;font-size:18px;line-height:1.45">{esc(txt)}</p>'))
        _notas(c, "cenario", "O que isso pode mudar no banco?")
    elif tipo == "pedidos":
        dilemas = [c.cfg.eventos[e] for e in rot.get("dilemas", [])]
        if not dilemas:
            html(painel("Pedido do trimestre", "<p class='q' style='margin:0'>Nenhum pedido neste trimestre.</p>"))
        for ev in dilemas:
            with st.container(border=True):
                html(f'<p class="h" style="color:#F2A93B">{esc(ev["origem"])}</p><p style="margin:6px 0;font-size:18px;font-weight:600">{esc(ev["titulo"])}</p>'
                     f'<p style="color:#C3CAD5;margin:0 0 8px">{esc(ev.get("texto", ""))}</p>')
                prop = ev.get("proposta")
                origem = f"evento:{ev['id']}"
                if prop and prop.get("tipo") in OPERACOES_SUPORTADAS:
                    if any(p["origem"] == origem for p in c.reuniao["propostas"]):
                        st.caption("Já está na mesa.")
                    elif st.button("Levar à mesa", key=f"mesa_{ev['id']}"):
                        rodada.nova_proposta(c.reuniao, prop, origem=origem)
                        c.salvar_reuniao()
                        st.rerun()
    elif tipo == "problema":
        html(painel("O que muda no banco com cada proposta", ""))
        _mesa(c)
        _notas(c, "problema", "Qual é o problema e por que ele acontece?")
    elif tipo == "alternativas":
        html(painel("Alternativas na mesa", ""))
        _mesa(c)
        st.page_link(navegacao.pagina("operacoes"), label="Montar outra proposta na Central de operações",
                     icon=":material/add:")
    elif tipo == "risco":
        html(painel("Qual o risco de cada uma?", ""))
        _mesa(c, mostrar_risco=True)
        _notas(c, "risco", "Riscos levantados")
    elif tipo == "discussao":
        html(painel("Discussão livre", "<p style='margin:0'>Fala quem quiser. Depois, votação.</p>"))
        _mesa(c)
    elif tipo == "votacao":
        html(painel("Votação · maioria decide, empate = não fazer", ""))
        if not c.reuniao["propostas"]:
            st.info("Nada para votar. O banco segue como está.")
        for p in c.reuniao["propostas"]:
            with st.container(border=True):
                st.markdown(f"**{p['descricao']}**")
                a, d, e = st.columns([1, 1, 1.4], vertical_alignment="bottom")
                sim = a.number_input("Sim", min_value=0, step=1, value=int(p["votos_sim"]), key=f"sim_{p['id']}")
                nao = d.number_input("Não", min_value=0, step=1, value=int(p["votos_nao"]), key=f"nao_{p['id']}")
                ok = sim > nao
                e.markdown(chip("aprovada" if ok else ("empate · não fazer" if sim == nao else "recusada"),
                                "#3CC48F" if ok else "#3A4453", claro=not ok), unsafe_allow_html=True)
                just = st.text_input("Por que decidimos assim", value=p.get("justificativa", ""), key=f"just_{p['id']}")
                esp = st.text_input("O que esperamos que aconteça", value=p.get("esperado", ""), key=f"esp_{p['id']}")
                if (sim, nao, just, esp) != (p["votos_sim"], p["votos_nao"], p.get("justificativa", ""), p.get("esperado", "")):
                    p.update(votos_sim=sim, votos_nao=nao, justificativa=just, esperado=esp)
                    c.salvar_reuniao()
    elif tipo == "revelar":
        aprov = [p for p in c.reuniao["propostas"] if rodada.aprovada(p)]
        corpo = "".join(f"<li>{esc(p['descricao'])}</li>" for p in aprov) or "<li>Nenhuma operação: o banco segue como está.</li>"
        html(painel("O que será executado", f'<ul style="margin:0;padding-left:18px;line-height:1.8">{corpo}</ul>'))
        erro = rodada.validar(c.cfg, c.arm, c.reuniao)
        if erro:
            st.error(f"Não dá para rodar o trimestre: {erro}")
            return
        st.caption("O CDI real do trimestre e os choques só aparecem agora.")
        if st.button(f"Revelar e rodar o T{c.n}", type="primary"):
            if acao(temporada.fechar, c.cfg, c.arm, versao=c.versao):
                st.switch_page(navegacao.pagina("fechamento"))


def _novidade(c) -> None:
    """Pergunta-gatilho e o botão de liberar o nível novo (só nas reuniões que abrem nível)."""
    nov = temporada.novidade(c.cfg.reunioes, c.n)
    if c.rot.get("pergunta"):
        html(painel("A pergunta", f'<p style="margin:0;font-size:20px;font-weight:600;line-height:1.35">{esc(c.rot["pergunta"])}</p>'))
    if not nov:
        return
    if c.est.get("novidade_liberada"):
        itens = "".join(f"<li>{esc(o)}</li>" for o in nov["operacoes"]) or "<li>telas novas no menu</li>"
        html(f"""<div class="pn" style="border-color:#1F4A3A;background:#0F1C17"><p class="h" style="color:#3CC48F">Novo no cardápio · nível {nov['ate']}</p>
        <ul style="margin:8px 0 0;padding-left:18px;font-size:16px;line-height:1.7">{itens}</ul></div>""")
    elif c.diretor:
        st.caption("Depois da dor e da pergunta:")
        if st.button("Liberar a novidade de hoje", type="primary"):
            if acao(temporada.liberar, c.cfg, c.arm, versao=c.versao):
                st.rerun()


def _fora_da_reuniao(c) -> bool:
    """Telas do comitê quando a reunião ainda não começou ou já terminou. Devolve True se tratou."""
    if c.fase == "pronta":
        titulo(f"Comitê da semana · R{c.n}", "A reunião ainda não começou")
        html(painel("Pronta", f'<p style="margin:0;font-size:16px">A R{c.n} está preparada. A pauta, o cronômetro e os eventos aparecem quando o diretor começar.</p>'))
        if c.diretor and st.button(f"Começar a R{c.n}", type="primary"):
            if acao(temporada.comecar, c.cfg, c.arm, versao=c.versao):
                st.rerun()
        return True
    if c.fase == "fechada":
        titulo(f"Comitê da semana · R{c.n}", "Reunião encerrada")
        html(painel("Encerrada", f'<p style="margin:0;font-size:16px">O trimestre da R{c.n} já rodou. '
                    "O resultado está no Fechamento; a próxima reunião se prepara no Painel do diretor.</p>"))
        a, b = st.columns(2)
        a.page_link(navegacao.pagina("fechamento"), label="Ver o fechamento", icon=":material/insights:")
        if c.diretor:
            b.page_link(navegacao.pagina("diretor"), label="Ir para o Painel do diretor", icon=":material/dashboard:")
        return True
    return False


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "comite"):
        return
    aviso_pendente()
    if c.encerrada:
        titulo("Comitê da semana", "A temporada acabou.")
        return
    if _fora_da_reuniao(c):
        return
    pauta = PAUTA_CARGOS if c.nivel >= 2 else PAUTA_GRUPO
    st_ = c.reuniao
    etapa = min(st_.get("etapa", 0), len(pauta) - 1)
    nome, minutos, tipo = pauta[etapa]
    esq_t, dir_t = st.columns([4, 1], vertical_alignment="bottom")
    with esq_t:
        sub = "Sem cargos até a R4 · o diretor conduz e as perguntas vão para o grupo todo" if c.nivel < 2 else "Cargos em ação"
        titulo(f"Comitê da semana · R{c.n}", sub, f"Passo {etapa + 1} de {len(pauta)}")
    with dir_t:
        _cronometro(st_.get("etapa_inicio"), minutos)

    esq, dir_ = st.columns([1, 2.4], gap="medium")
    with esq:
        itens = []
        for i, (n_, m, _) in enumerate(pauta):
            estilo = ("background:#2A2112;color:#fff;font-weight:600;border-radius:4px" if i == etapa
                      else "color:#7F8A99" if i < etapa else "")
            marca = "✓" if i < etapa else (f"{m}′" if m else "")
            itens.append(f'<li style="display:flex;justify-content:space-between;padding:7px 8px;{estilo}"><span>{esc(n_)}</span><span class="m">{marca}</span></li>')
        html(painel("Pauta", f'<ol style="list-style:none;margin:0;padding:0;font-size:13px">{"".join(itens)}</ol>'))
        v, p = st.columns(2)
        if v.button("Voltar", use_container_width=True, disabled=etapa == 0):
            st_["etapa"], st_["etapa_inicio"] = etapa - 1, _agora()
            c.salvar_reuniao()
            st.rerun()
        if p.button("Próximo passo", type="primary", use_container_width=True, disabled=etapa >= len(pauta) - 1):
            st_["etapa"], st_["etapa_inicio"] = etapa + 1, _agora()
            c.salvar_reuniao()
            st.rerun()
        if not st_.get("etapa_inicio") and st.button("Iniciar cronômetro", use_container_width=True):
            st_["etapa_inicio"] = _agora()
            c.salvar_reuniao()
            st.rerun()
    with dir_:
        _etapa(c, tipo)
