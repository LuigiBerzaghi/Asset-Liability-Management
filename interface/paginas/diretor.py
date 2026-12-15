"""B1 · Painel do diretor (versão mínima): prévia, voltar rodada e conferência."""
import random

import streamlit as st

from motor import checar_identidade
from motor.formato import num, pct

from .. import navegacao
from ..componentes import cabecalho, chip, esc, guarda, html, painel, titulo
from ..estado import ctx, senha_diretor

CHECKLIST = ["Aula pronta", "Abertura revisada", "Ficha do nível anterior revisada", "Presença marcada"]


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "diretor"):
        return
    html('<div class="alerta">Não projete esta tela. Ela mostra o roteiro e os eventos ainda não revelados.</div>')
    titulo("Painel do diretor", "A próxima reunião está pronta?")
    _, padrao = senha_diretor()
    if padrao:
        st.warning("A senha do diretor ainda é a padrão. Defina `senha_diretor` nos secrets do Streamlit ou a variável ALM_SENHA_DIRETOR.")

    if not c.encerrada:
        rot = c.rot
        esq, dir_ = st.columns([1.6, 1], gap="medium")
        with esq:
            focus = rot.get("focus") or {}
            corpo = f"""<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;font-size:13px;line-height:1.5">
            <div><span class="h">Nível</span><br>{rot['nivel']}</div><div><span class="h">Aula</span><br>{esc(rot['aula'])}</div>
            <div><span class="h">Abertura</span><br>{esc(rot.get('abertura') or 'revisão da reunião anterior')}</div>
            <div><span class="h">Focus que a turma vai ver</span><br>{esc(focus.get('texto', '—')) if rot['nivel'] >= 1 else 'ainda oculto (nível 0)'}</div></div>
            <div class="destaque" style="margin-top:12px"><p class="h" style="color:#F2A93B">Roteiro macro do T{c.n} · só aqui</p>
            <p style="margin:6px 0 0">CDI do trimestre: <span class="m">{pct(rot['cdi'])}</span> · {esc(rot.get('copom', ''))}</p></div>"""
            html(painel(f"Próxima reunião · R{c.n}", corpo))
        with dir_:
            itens = []
            for e in rot.get("dilemas", []):
                itens.append(f'<div style="margin-bottom:8px">{chip("dilema", "#F2A93B")} {esc(c.cfg.eventos[e]["titulo"])}</div>')
            for e in rot.get("choques", []):
                itens.append(f'<div style="margin-bottom:8px">{chip("choque", "#B58CFF")} {esc(c.cfg.eventos[e]["titulo"])}</div>')
            html(painel(f"Eventos da R{c.n}", "".join(itens) or "<p class='q' style='margin:0'>Nenhum evento planejado.</p>"))
            if rot.get("sorteio"):
                atual = c.reuniao.get("choque_sorteado")
                nome = c.cfg.eventos[atual]["titulo"] if atual else "ainda não sorteado"
                st.markdown(f"**Choque sorteado:** {nome}")
                if st.button("Sortear de novo" if atual else "Sortear o choque"):
                    c.reuniao["choque_sorteado"] = random.choice(rot["sorteio"])
                    c.salvar_reuniao()
                    st.rerun()

        with st.container(border=True):
            html('<p class="h">Checklist da reunião</p>')
            cols = st.columns(len(CHECKLIST))
            mudou = False
            for col, item in zip(cols, CHECKLIST):
                v = col.checkbox(item, value=c.reuniao["checklist"].get(item, False), key=f"chk_{c.n}_{item}")
                if v != c.reuniao["checklist"].get(item, False):
                    c.reuniao["checklist"][item] = v
                    mudou = True
            if mudou:
                c.salvar_reuniao()
        st.page_link(navegacao.pagina("comite"), label=f"Iniciar a R{c.n}", icon=":material/play_arrow:")

    esq, meio, dir_ = st.columns(3, gap="medium")
    with esq:
        with st.container(border=True):
            html('<p class="h">Controle da rodada</p>')
            if c.trimestre >= 1:
                conf = st.checkbox(f"Confirmo voltar para o fechamento do T{c.trimestre - 1}")
                if st.button("Voltar uma rodada", disabled=not conf):
                    c.arm.voltar_rodada()
                    st.rerun()
            else:
                st.caption("Nada para desfazer: o banco está na abertura.")
            conf2 = st.checkbox("Confirmo apagar a temporada e começar do zero")
            if st.button("Reiniciar a temporada", disabled=not conf2):
                c.arm.reiniciar()
                st.rerun()
    with meio:
        avisos = "".join(f"<li>{esc(a)}</li>" for a in c.cfg.avisos)
        erros = "".join(f"<li style='color:#FF8A8A'>{esc(e)}</li>" for e in c.cfg.erros)
        corpo = (f"<p style='margin:0 0 8px;font-size:13px'>roteiro.yaml: {len(c.cfg.reunioes)} reuniões · eventos.yaml: {len(c.cfg.eventos)} eventos</p>"
                 + (f"<ul style='margin:0;padding-left:18px;font-size:12px;color:#C3CAD5;line-height:1.5'>{erros}{avisos}</ul>" if (avisos or erros)
                    else "<p class='q' style='margin:0'>Nenhum aviso.</p>")
                 + "<p style='margin:8px 0 0;font-size:12px;color:#9AA4B2'>A edição continua nos arquivos da pasta config.</p>")
        html(painel("Arquivos de configuração", corpo))
    with dir_:
        b = c.banco
        dif = checar_identidade(b)
        linhas = [
            ("Ativo = passivo + PL", f"{num(b.ativo, 1)} = {num(b.passivo, 1)} + {num(b.patrimonio, 1)}", abs(dif) < 1e-6),
            ("Caixa não negativo", num(b.caixa, 2), b.caixa >= -1e-9),
        ]
        corpo = "".join(f'<div style="display:flex;justify-content:space-between;gap:8px;font-size:12.5px;margin-bottom:8px">'
                        f'<span>{esc(n)}</span><span class="m" style="color:{"#3CC48F" if ok else "#FF8A8A"}">{v}</span></div>'
                        for n, v, ok in linhas)
        html(painel(f"Checagens do motor · T{c.trimestre}", corpo))
