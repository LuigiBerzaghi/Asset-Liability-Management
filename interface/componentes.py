"""Peças visuais reaproveitadas pelas telas."""
from __future__ import annotations

import html as _html

import streamlit as st

from motor.formato import num, pct, sinal

from .estado import Ctx, ano_tri, data_br
from .tema import CORES, INDEXADOR
from .telas import POR_CHAVE, Tela, aberta, pronta, reuniao_que_abre

LOCK_SVG = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            'stroke-width="2" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2"/>'
            '<path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>')


def esc(s) -> str:
    return _html.escape(str(s))


def html(s: str) -> None:
    """Renderiza HTML sem que a indentação vire bloco de código."""
    st.markdown("\n".join(l.strip() for l in s.splitlines()), unsafe_allow_html=True)


def chip(texto: str, cor: str, claro: bool = False) -> str:
    cor_texto = "#E7EAF0" if claro else "#0B0E13"
    return f'<span class="ch" style="background:{cor};color:{cor_texto}">{esc(texto)}</span>'


def chip_indexador(chave: str) -> str:
    nome, cor = INDEXADOR[chave]
    return chip(nome, cor, claro=(chave == "sem"))


def titulo(h1: str, sub: str = "", direita: str = "") -> None:
    html(f"""<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:12px;margin:4px 0 14px">
    <div><h1 style="margin:0;font-size:24px;font-weight:600;padding:0">{esc(h1)}</h1>
    <p style="margin:4px 0 0;color:#9AA4B2">{esc(sub)}</p></div>
    <span style="font-size:12px;color:#9AA4B2">{direita}</span></div>""")


def kpi(rotulo: str, valor: str, sub: str = "", cor: str | None = None) -> str:
    estilo = f"color:{cor}" if cor else ""
    return (f'<div class="pn"><p class="h">{esc(rotulo)}</p><div class="kpi-v" style="{estilo}">{valor}</div>'
            f'<div class="kpi-s">{sub}</div></div>')


def kpis(itens: list[str]) -> None:
    html('<div class="kpis">' + "".join(itens) + "</div>")


def tabela(colunas: list[tuple[str, str]], linhas: list[list[str]], rodape: list[str] | None = None,
           larguras: list[int] | None = None) -> str:
    """colunas = [(título, 'l'|'r')]. Células já em HTML."""
    th = "".join(
        f'<th scope="col" class="{"r" if a == "r" else ""}"'
        + (f' style="width:{larguras[i]}%"' if larguras else "") + f">{esc(c)}</th>"
        for i, (c, a) in enumerate(colunas))
    corpo = "".join(
        "<tr>" + "".join(f'<td class="{"r m" if colunas[i][1] == "r" else ""}">{v}</td>' for i, v in enumerate(l)) + "</tr>"
        for l in linhas)
    pe = ""
    if rodape:
        pe = "<tfoot><tr>" + "".join(
            f'<td class="{"r m" if colunas[i][1] == "r" else ""}">{v}</td>' for i, v in enumerate(rodape)) + "</tr></tfoot>"
    return f'<table class="t"><thead><tr>{th}</tr></thead><tbody>{corpo}</tbody>{pe}</table>'


def painel(rotulo: str, corpo: str, extra_estilo: str = "") -> str:
    return f'<div class="pn" style="{extra_estilo}"><p class="h" style="margin-bottom:10px">{esc(rotulo)}</p>{corpo}</div>'


FASE_CHIP = {"pronta": ("PRONTA", "#5AA9FF", "#06213D"), "andamento": ("AO VIVO", "#3CC48F", "#05281B"),
             "fechada": ("ENCERRADA", "#3A4453", "#E7EAF0")}


def faixa_ensaio() -> None:
    html("""<div style="background:#2A1F47;border:1px solid #6B55B8;color:#DCD2FF;border-radius:6px;padding:8px 14px;
    margin:0 0 10px;font-size:13px;display:flex;gap:10px;align-items:center"><strong style="letter-spacing:.08em">ENSAIO</strong>
    <span>Nada do que você fizer aqui é salvo. A turma continua vendo o banco de verdade. Para sair, use o Painel do diretor.</span></div>""")


def cabecalho(c: Ctx) -> None:
    """Faixa do topo: temporada, reunião, fase, CDI, nível e o modo de acesso."""
    if c.ensaio:
        faixa_ensaio()
    esquerda, direita = st.columns([6, 2.2], vertical_alignment="center")
    if c.encerrada:
        reuniao = f"Temporada encerrada · T{c.trimestre}"
        fase = ""
    else:
        reuniao = f"R{c.n} · {ano_tri(c.n)}"
        nome, fundo, texto = FASE_CHIP[c.fase]
        data = data_br(c.rot.get("data")) if c.fase == "pronta" else ""
        fase = (f'<span class="ch" style="background:{fundo};color:{texto};letter-spacing:.06em">{nome}'
                f'{" · " + esc(data) if data else ""}</span>')
    nivel_txt = {0: "o banco básico", 1: "mercado e LFT", 2: "risco e liquidez", 3: "títulos e curva",
                 4: "DI futuro"}.get(c.nivel, "")
    with esquerda:
        html(f"""<div class="topo"><span><span class="h">Temporada 1</span>&nbsp;&nbsp;<strong class="m" style="font-size:14px">{reuniao}</strong></span>
        {fase}<span class="m"><span class="q">CDI</span> {pct(c.banco.cdi)}</span>
        <span style="color:#F2A93B;font-weight:600">NÍVEL {c.nivel} · {nivel_txt}</span></div>""")
    with direita:
        if c.modo == "diretor":
            a, b = st.columns([3, 1], vertical_alignment="center")
            a.toggle("Ver como observador", key="ver_como_observador")
            if b.button("Sair", key="sair_diretor"):
                st.session_state.pop("modo", None)
                st.session_state.pop("ver_como_observador", None)
                st.rerun()
        else:
            if st.button("Sair", key="sair_topo"):
                st.session_state.pop("modo", None)
                st.rerun()
    html('<div style="border-bottom:1px solid #222A35;margin:6px 0 14px"></div>')


def acao(fn, *args, sucesso: str | None = None, **kwargs):
    """Roda uma ação da temporada/roteiro; mostra o erro em português em vez de quebrar a tela."""
    from motor.roteiro import ErroRoteiro
    from motor.simulacao import ErroOperacao
    from motor.temporada import ErroTemporada

    try:
        r = fn(*args, **kwargs)
    except ErroRoteiro as e:
        st.error(str(e) + ("\n\n" + "\n".join(f"- {x}" for x in e.erros) if len(e.erros) > 1 or str(e) not in e.erros else ""))
        return None
    except (ErroTemporada, ErroOperacao) as e:
        st.error(str(e))
        return None
    if sucesso:
        st.session_state["_aviso"] = sucesso
    return r if r is not None else True


def aviso_pendente() -> None:
    """Mostra a mensagem deixada pela última ação (sobrevive ao st.rerun)."""
    msg = st.session_state.pop("_aviso", None)
    if msg:
        st.success(msg)


def faixa_temporada(c: Ctx) -> None:
    cel = []
    cdis = {s["trimestre"]: s.get("cdi") for s in c.snaps if s["trimestre"] > 0}
    for r in c.cfg.reunioes:
        k = r["numero"]
        if k in cdis:
            cel.append(f'<div class="m" style="background:#1A212C;color:#9AA4B2">R{k}<span class="f2"><br>{num(cdis[k] * 100, 1)}%</span></div>')
        elif k == c.n:
            rot_ = "agora" if c.fase == "andamento" else "próxima"
            cel.append(f'<div class="m" style="background:#F2A93B;color:#14100A;font-weight:600">R{k}<span class="f2"><br>{rot_}</span></div>')
        else:
            cel.append(f'<div class="m" style="border:1px dashed #2E3846;color:#6E7887">R{k}<span class="f2"><br>—</span></div>')
    total = len(c.cfg.reunioes)
    anos = total / 4
    anos_txt = f"{num(anos, 0 if anos.is_integer() else 1)} ano{'s' if anos != 1 else ''}"
    html(painel(f"Temporada 1 · {total} reuniões = {anos_txt} simulados",
                f'<div class="faixa" style="grid-template-columns:repeat({total},minmax(0,1fr))">' + "".join(cel) + "</div>"))


def barra(frac: float, cor: str, marca: float | None = None, altura: int = 8) -> str:
    frac = max(0.0, min(1.0, frac))
    m = (f'<div style="position:absolute;left:{marca * 100:.1f}%;top:-3px;width:2px;height:{altura + 6}px;'
         f'background:#E7EAF0"></div>') if marca is not None else ""
    return (f'<div class="barra" style="height:{altura}px"><div style="width:{frac * 100:.1f}%;height:{altura}px;'
            f'background:{cor};border-radius:4px"></div>{m}</div>')


def bloqueada(tela: Tela, c: Ctx, motivo: str | None = None) -> None:
    quando = reuniao_que_abre(tela, c.cfg)
    if motivo:
        texto = motivo
    elif quando.startswith("R"):
        nivel = f" · nível {tela.nivel}" if tela.nivel is not None else ""
        texto = f"Abre na {quando}{nivel}"
    else:
        texto = f"Abre em {quando}"
    html(f"""<div style="display:flex;justify-content:center;padding:60px 0">
    <div class="pn" style="max-width:520px;width:100%;padding:28px;display:flex;flex-direction:column;gap:14px">
    <div style="display:flex;align-items:center;gap:12px"><div style="width:44px;height:44px;border-radius:6px;background:#1C2533;display:flex;align-items:center;justify-content:center;color:#F2A93B">{LOCK_SVG}</div>
    <div><p class="h" style="color:#F2A93B">{esc(texto)}</p><strong style="font-size:18px">{esc(tela.titulo)}</strong></div></div>
    <p style="margin:0;line-height:1.55;color:#C3CAD5">Esta tela vai responder: {esc(tela.pergunta)}</p>
    <p style="margin:0;font-size:12px;color:#9AA4B2">Os instrumentos novos aparecem quando a equipe sentir falta deles.</p>
    </div></div>""")


def em_construcao(tela: Tela) -> None:
    html(f"""<div style="display:flex;justify-content:center;padding:60px 0">
    <div class="pn" style="max-width:520px;width:100%;padding:28px">
    <p class="h" style="color:#5AA9FF">Em construção · entrega {tela.entrega}</p>
    <strong style="font-size:18px;display:block;margin:6px 0 10px">{esc(tela.titulo)}</strong>
    <p style="margin:0;line-height:1.55;color:#C3CAD5">A tela já está liberada pelo nível, mas ainda não foi desenvolvida.
    Pergunta que ela vai responder: {esc(tela.pergunta)}</p></div></div>""")


def so_diretor() -> None:
    html("""<div class="pn" style="max-width:520px;margin:60px auto;padding:28px">
    <p class="h">Só o diretor</p><p style="margin:8px 0 0;color:#C3CAD5">Esta tela fica com o diretor durante a reunião.</p></div>""")


def guarda(c: Ctx, chave: str) -> bool:
    """Decide se a tela pode ser mostrada. Mostra o aviso certo e devolve False se não puder."""
    tela = POR_CHAVE[chave]
    if tela.so_diretor and not c.diretor:
        so_diretor()
        return False
    if not aberta(tela, c.nivel, c.n) and not (tela.so_diretor and tela.nivel == 0):
        bloqueada(tela, c)
        return False
    if not pronta(tela):
        em_construcao(tela)
        return False
    return True


def fmt_mi(x: float, casas: int = 2) -> str:
    return num(x, casas)


__all__ = ["acao", "aviso_pendente", "faixa_ensaio", "html", "chip", "chip_indexador", "titulo", "kpi", "kpis", "tabela", "painel", "cabecalho",
           "faixa_temporada", "barra", "bloqueada", "em_construcao", "so_diretor", "guarda", "esc",
           "num", "pct", "sinal", "CORES"]
