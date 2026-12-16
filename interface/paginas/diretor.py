"""B1 · Painel do diretor: em que ponto a temporada está e qual é o próximo clique."""
import json
import random
from datetime import date

import streamlit as st

from motor import checar_identidade, roteiro, temporada
from motor.formato import num, pct

from .. import navegacao
from ..componentes import acao, aviso_pendente, cabecalho, chip, esc, guarda, html, painel, titulo
from ..estado import ctx, data_br, entrar_ensaio, sair_ensaio, senha_diretor

CHECKLIST = ["Aula pronta", "Abertura revisada", "Ficha da reunião anterior revisada", "Presença marcada"]
EFEITOS = {"saque": "Saque de depósitos (% dos depósitos)", "calote": "Calote na carteira (R$ mi)",
           "credito": "Pedido de crédito prefixado", "concorrencia": "Concorrente muda a taxa (% do CDI)",
           "nenhum": "Só a notícia, sem efeito no banco"}


# ---------------------------------------------------------------- janelas de confirmação
@st.dialog("Avançar para a próxima reunião")
def _janela_avancar(c):
    prev = temporada.previa_avanco(c.cfg, c.est)
    if prev["fim"]:
        st.markdown(f"A R{c.n} foi a última do roteiro. Avançar **encerra a temporada**.")
    else:
        nov = prev["libera"]
        linhas = [
            f"**R{prev['numero']}**" + (f" · {data_br(prev['data'])}" if prev.get("data") else " · sem data no roteiro"),
            f"Nível {prev['nivel']} · aula: {prev['aula']}",
            ("Novidade do nível " + str(nov["ate"]) + ": " + ", ".join(nov["operacoes"] or ["telas novas"])
             + ". Fica trancada até você clicar em **Liberar novidade** durante a aula.") if nov else "Não abre nível novo.",
            f"{len(prev['dilemas'])} evento(s) de decisão: " + ("; ".join(prev["dilemas"]) if prev["dilemas"] else "nenhum"),
            f"{prev['n_choques']} choque(s) escondido(s) até o fechamento",
        ]
        st.markdown("\n".join(f"- {l}" for l in linhas))
        st.caption("A turma passa a ver só o número e a data da próxima reunião, a ficha da R"
                   f"{c.n} e o banco como terminou. Depois de avançar, dá para desfazer enquanto a próxima reunião não começar.")
    a, b = st.columns(2)
    if a.button("Confirmar", type="primary", use_container_width=True):
        if acao(temporada.avancar, c.cfg, c.arm, versao=c.versao,
                sucesso="Pronto. A próxima reunião está preparada." if not prev["fim"] else "Temporada encerrada."):
            st.rerun()
    if b.button("Cancelar", use_container_width=True):
        st.rerun()


@st.dialog("Liberar a novidade do nível")
def _janela_liberar(c):
    nov = temporada.novidade(c.cfg.reunioes, c.n)
    st.markdown(f"A turma passa do nível {nov['de']} para o **nível {nov['ate']}**.")
    if nov["operacoes"]:
        st.markdown("Operações novas: " + ", ".join(nov["operacoes"]) + ".")
    if nov["em_construcao"]:
        st.caption("Ainda em construção no app: " + ", ".join(nov["em_construcao"]) + ".")
    st.caption("Libere depois da dor e da pergunta. As telas novas aparecem no menu de todos na hora.")
    a, b = st.columns(2)
    if a.button("Liberar agora", type="primary", use_container_width=True):
        if acao(temporada.liberar, c.cfg, c.arm, versao=c.versao, sucesso=f"Nível {nov['ate']} liberado."):
            st.rerun()
    if b.button("Ainda não", use_container_width=True):
        st.rerun()


# ---------------------------------------------------------------- blocos
def _estado(c) -> None:
    rot = c.rot
    esq, dir_ = st.columns([1.7, 1], gap="medium", vertical_alignment="center")
    if c.encerrada:
        with esq:
            html(painel("Temporada", '<p style="margin:0;font-size:22px;font-weight:600">Temporada encerrada</p>'
                        f'<p class="q" style="margin:6px 0 0">{c.trimestre} trimestres jogados.</p>'))
        return
    nome_fase = {"pronta": "pronta", "andamento": "ao vivo", "fechada": "encerrada"}[c.fase]
    data = data_br(rot.get("data")) or "sem data"
    nov = temporada.novidade(c.cfg.reunioes, c.n)
    if nov and c.fase != "fechada" and not c.est.get("novidade_liberada"):
        linha_nov = f'<span style="color:#F2A93B">Abre o nível {nov["ate"]} na aula ({", ".join(nov["operacoes"]) or "telas novas"}).</span>'
    elif nov:
        linha_nov = f'<span style="color:#3CC48F">Nível {nov["ate"]} liberado.</span>'
    else:
        linha_nov = "Não abre nível novo."
    with esq:
        html(f"""<div class="pn" style="border-color:#3A4658"><p class="h">Agora</p>
        <p style="margin:6px 0 0;font-size:26px;font-weight:700">R{c.n} · {nome_fase} <span style="font-size:15px;color:#9AA4B2;font-weight:500">· {esc(data)}</span></p>
        <p style="margin:6px 0 0;color:#C3CAD5">{esc(rot.get('aula', ''))}</p>
        <p style="margin:6px 0 0;font-size:13px">{linha_nov}</p></div>""")
    acao_, rotulo = temporada.botao_principal(c.cfg.reunioes, c.est)
    with dir_:
        with st.container(key="bt_grande"):
            if st.button(rotulo, type="primary", use_container_width=True, disabled=acao_ == "nenhum"):
                if acao_ == "comecar":
                    if acao(temporada.comecar, c.cfg, c.arm, versao=c.versao):
                        st.switch_page(navegacao.pagina("comite"))
                elif acao_ == "liberar":
                    _janela_liberar(c)
                elif acao_ == "comite":
                    st.switch_page(navegacao.pagina("comite"))
                elif acao_ == "avancar":
                    _janela_avancar(c)
        dica = {"comecar": "Abre a reunião: a faixa AO VIVO aparece para todos.",
                "liberar": "Depois da dor e da pergunta, libere o nível novo.",
                "comite": "O trimestre fecha no último passo do comitê.",
                "avancar": "Prepara a próxima reunião. Dá para desfazer."}.get(acao_, "")
        st.caption(dica)
        if c.fase == "andamento" and acao_ == "liberar":
            st.page_link(navegacao.pagina("comite"), label="Ir para o comitê sem liberar", icon=":material/arrow_forward:")


def _secundarias(c) -> None:
    itens = []
    if temporada.pode_desfazer_avanco(c.arm, c.est):
        itens.append("desfazer")
    if c.fase == "andamento":
        itens.append("cancelar")
    if c.fase in ("pronta", "andamento") and not c.encerrada:
        itens.append("sem_decisoes")
    if c.fase == "fechada":
        itens.append("reabrir")
    itens.append("editor")
    cols = st.columns(max(len(itens), 3))
    for col, item in zip(cols, itens):
        if item == "desfazer":
            if col.button(f"Desfazer avanço (voltar à R{c.n - 1})", use_container_width=True,
                          help=f"Volta para a R{c.n - 1} encerrada. Vale enquanto a R{c.n} não começar."):
                if acao(temporada.desfazer_avanco, c.cfg, c.arm, versao=c.versao, sucesso="Avanço desfeito."):
                    st.rerun()
        elif item == "cancelar":
            if col.button("Voltar para pronta", use_container_width=True, help="Para quando a reunião começou sem querer."):
                if acao(temporada.cancelar_inicio, c.cfg, c.arm, versao=c.versao, sucesso="A reunião voltou para 'pronta'."):
                    st.rerun()
        elif item == "sem_decisoes":
            with col.popover("Fechar sem decisões", use_container_width=True):
                st.caption("Para quando a reunião não aconteceu ou não houve votação. O trimestre roda com o banco como está; "
                           "as propostas na mesa ficam como não votadas.")
                if st.button("Fechar o trimestre sem decisões", type="primary"):
                    if acao(temporada.fechar, c.cfg, c.arm, versao=c.versao, sem_decisoes=True,
                            sucesso=f"T{c.n} fechado sem decisões."):
                        st.rerun()
        elif item == "reabrir":
            with col.popover(f"Reabrir a R{c.n}", use_container_width=True):
                st.caption(f"Apaga o fechamento do T{c.n} e devolve as propostas e os votos à mesa. Use se houve erro de voto ou de clique.")
                if st.button("Reabrir", type="primary"):
                    if acao(temporada.reabrir, c.cfg, c.arm, versao=c.versao, sucesso=f"R{c.n} reaberta."):
                        st.rerun()
        elif item == "editor":
            col.page_link(navegacao.pagina("roteiro"), label="Editor do roteiro", icon=":material/edit_note:")


def _aba_reuniao(c) -> None:
    alvo = roteiro.primeira_editavel(c.est)
    rot = c.cfg.reuniao(alvo)
    if rot is None:
        st.info("Não há próxima reunião no roteiro.")
        return
    if alvo != c.n:
        st.caption(f"A R{c.n} já foi encerrada. Abaixo, a preparação da R{alvo}.")
    esq, dir_ = st.columns([1.6, 1], gap="medium")
    with esq:
        focus = rot.get("focus") or {}
        material = rot.get("material")
        corpo = f"""<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;font-size:13px;line-height:1.5">
        <div><span class="h">Nível</span><br>{rot.get('nivel', 0)}</div><div><span class="h">Aula</span><br>{esc(rot.get('aula', ''))}</div>
        <div><span class="h">Abertura (a dor)</span><br>{esc(rot.get('abertura') or 'revisão da reunião anterior')}</div>
        <div><span class="h">Pergunta-gatilho</span><br>{esc(rot.get('pergunta') or '—')}</div>
        <div><span class="h">Focus que a turma vai ver</span><br>{esc(focus.get('texto', '—'))}</div>
        <div><span class="h">Material</span><br>{f'<a href="{esc(material)}" target="_blank">abrir</a>' if material else '—'}</div></div>
        <div class="destaque" style="margin-top:12px"><p class="h" style="color:#F2A93B">Macro do T{alvo} · só aqui</p>
        <p style="margin:6px 0 0">CDI do trimestre: <span class="m">{pct(rot['cdi'])}</span> · {esc(rot.get('copom', ''))}</p></div>"""
        html(painel(f"Roteiro da R{alvo}", corpo))
    with dir_:
        itens = []
        for e in rot.get("dilemas", []):
            ev = c.cfg.eventos.get(e, {"titulo": e})
            itens.append(f'<div style="margin-bottom:8px">{chip("decisão", "#F2A93B")} {esc(ev["titulo"])}</div>')
        for e in rot.get("choques", []):
            ev = c.cfg.eventos.get(e, {"titulo": e})
            itens.append(f'<div style="margin-bottom:8px">{chip("choque", "#B58CFF")} {esc(ev["titulo"])}</div>')
        html(painel(f"Eventos da R{alvo}", "".join(itens) or "<p class='q' style='margin:0'>Nenhum evento planejado.</p>"))
        if rot.get("sorteio") and c.reuniao is not None and alvo == c.n:
            atual = c.reuniao.get("choque_sorteado")
            nome = c.cfg.eventos[atual]["titulo"] if atual in c.cfg.eventos else "ainda não sorteado"
            st.markdown(f"**Choque sorteado:** {nome}")
            if st.button("Sortear de novo" if atual else "Sortear o choque"):
                c.reuniao["choque_sorteado"] = random.choice(rot["sorteio"])
                c.salvar_reuniao()
                st.rerun()
    if c.reuniao is not None and alvo == c.n:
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


def _salvar(c, novo, motivo, acao_nome, extras=None, sucesso="Roteiro atualizado."):
    r = acao(roteiro.salvar_versao, c.cfg, c.arm, c.est, novo, extras, motivo=motivo, acao=acao_nome)
    if r:
        k, avisos = r
        st.session_state["_aviso"] = f"{sucesso} Versão {k} do roteiro salva." + (
            " Atenção: " + " ".join(avisos) if avisos else "")
        st.rerun()


def _aba_ajustar(c) -> None:
    alvo = roteiro.primeira_editavel(c.est)
    rot = c.cfg.reuniao(alvo)
    if rot is None:
        st.info("Não há reunião futura para ajustar.")
        return
    st.caption(f"Ajustes para a **R{alvo}**. Cada ajuste vira uma versão nova do roteiro e uma linha no Diário do diretor. "
               "Para mexer em várias reuniões de uma vez, use o Editor do roteiro.")
    lim = alvo
    eventos_da = rot.get("dilemas", []) + rot.get("choques", [])
    nome_ev = lambda e: c.cfg.eventos.get(e, {}).get("titulo", e)  # noqa: E731
    a, b = st.columns(2, gap="medium")
    with a:
        with st.expander("Trocar, tirar ou adiar um evento", expanded=False):
            if not eventos_da:
                st.caption("A reunião não tem eventos.")
            else:
                with st.form("f_trocar"):
                    ev = st.selectbox("Evento da reunião", eventos_da, format_func=nome_ev)
                    candidatos = [k for k, v in c.cfg.eventos.items()
                                  if v.get("nivel", 0) <= rot.get("nivel", 0) and k not in eventos_da]
                    o_que = st.radio("O que fazer", ["Trocar por outro", "Adiar para a reunião seguinte", "Tirar"], horizontal=True)
                    novo_ev = st.selectbox("Trocar por", candidatos, format_func=nome_ev) if candidatos else None
                    motivo = st.text_input("Motivo", placeholder="ex.: a turma já discutiu isso na semana passada")
                    if st.form_submit_button("Aplicar", type="primary"):
                        r = None
                        if o_que == "Trocar por outro" and novo_ev:
                            r = acao(roteiro.trocar_evento, c.cfg.reunioes, alvo, lim, ev, novo_ev)
                            nome = "Evento trocado"
                        elif o_que.startswith("Adiar"):
                            r = acao(roteiro.adiar_evento, c.cfg.reunioes, alvo, lim, ev)
                            nome = "Evento adiado"
                        elif o_que == "Tirar":
                            r = acao(roteiro.tirar_evento, c.cfg.reunioes, alvo, lim, ev)
                            nome = "Evento retirado"
                        if r:
                            _salvar(c, r, motivo, nome)
        with st.expander("Evento extra (escrito agora)", expanded=False):
            with st.form("f_extra"):
                tipo = st.radio("Quando a turma vê", ["Decisão (antes de votar)", "Choque (só no fechamento)"], horizontal=True)
                titulo_ev = st.text_input("Título", placeholder="ex.: Fintech oferece 105% do CDI")
                texto = st.text_area("Texto para a turma", height=70)
                efeito = st.selectbox("Efeito no banco", list(EFEITOS), format_func=EFEITOS.get)
                v1, v2, v3 = st.columns(3)
                valor = v1.number_input("Valor", min_value=0.0, value=5.0, step=0.5,
                                        help="% dos depósitos (saque), R$ mi (calote ou crédito) ou % do CDI (concorrência)")
                taxa = v2.number_input("Taxa do crédito (% a.a.)", min_value=0.0, value=18.0, step=0.5)
                prazo = v3.number_input("Prazo do crédito (trimestres)", min_value=1, value=12, step=1)
                motivo = st.text_input("Motivo", key="mot_extra", placeholder="ex.: notícia real da semana")
                if st.form_submit_button("Incluir na reunião", type="primary"):
                    ev = acao(roteiro.novo_evento_extra, c.cfg, alvo, "dilema" if tipo.startswith("Decisão") else "choque",
                              titulo_ev, texto, efeito, valor, taxa, prazo)
                    if ev:
                        novo = acao(roteiro.incluir_evento, c.cfg.reunioes, alvo, lim, ev)
                        if novo:
                            _salvar(c, novo, motivo, f"Evento extra: {ev['titulo']}", extras={**roteiro.eventos_extra(c.cfg), ev["id"]: ev},
                                    sucesso=f"Evento \"{ev['titulo']}\" incluído na R{alvo}.")
    with b:
        with st.expander("Ajustar a macro (CDI, Copom, Focus)", expanded=False):
            with st.form("f_macro"):
                focus = rot.get("focus") or {}
                cdi = st.number_input("CDI do trimestre (% a.a.)", min_value=0.5, max_value=60.0, step=0.25,
                                      value=float(rot["cdi"] * 100))
                copom = st.text_input("Texto do Copom (revelado no fechamento)", value=rot.get("copom", ""))
                ftexto = st.text_input("Focus (a turma vê no começo)", value=focus.get("texto", ""))
                fcdi = st.number_input("CDI esperado pelo Focus (% a.a.)", min_value=0.5, max_value=60.0, step=0.25,
                                       value=float(focus.get("cdi_esperado", rot["cdi"]) * 100))
                motivo = st.text_input("Motivo", key="mot_macro")
                if st.form_submit_button("Aplicar", type="primary"):
                    novo = acao(roteiro.editar, c.cfg.reunioes, alvo, lim, cdi=round(cdi / 100, 6), copom=copom,
                                focus={"texto": ftexto, "cdi_esperado": round(fcdi / 100, 6)} if ftexto else None)
                    if novo:
                        _salvar(c, novo, motivo, "Macro ajustada")
        with st.expander("Data da reunião", expanded=False):
            with st.form("f_data"):
                atual = rot.get("data")
                try:
                    valor = date.fromisoformat(atual) if atual else None
                except ValueError:
                    valor = None
                nova = st.date_input("Data", value=valor, format="DD/MM/YYYY")
                motivo = st.text_input("Motivo", key="mot_data", placeholder="ex.: feriado, semana de provas")
                if st.form_submit_button("Salvar data", type="primary"):
                    novo = acao(roteiro.editar, c.cfg.reunioes, alvo, lim, data=nova.isoformat() if nova else None)
                    if novo:
                        _salvar(c, novo, motivo, "Reunião remarcada" if atual else "Data definida")


def _aba_sistema(c) -> None:
    _, padrao = senha_diretor()
    if padrao:
        st.warning("A senha do diretor ainda é a padrão. Defina `senha_diretor` nos secrets do Streamlit.")
    esq, meio, dir_ = st.columns(3, gap="medium")
    with esq:
        with st.container(border=True):
            html('<p class="h">Modo ensaio</p>')
            if c.ensaio:
                st.caption("Você está numa cópia. Nada é salvo.")
                if st.button("Sair do ensaio e descartar", type="primary", use_container_width=True):
                    sair_ensaio()
                    st.rerun()
            else:
                st.caption("Abre uma cópia do banco para testar a próxima reunião (decisões, fechamento) sem salvar nada.")
                if st.button("Abrir ensaio", use_container_width=True):
                    entrar_ensaio()
                    st.session_state["_aviso"] = "Ensaio aberto. Teste à vontade."
                    st.rerun()
        with st.container(border=True):
            html('<p class="h">Recomeçar</p>')
            manter = st.checkbox("Manter o roteiro editado", value=True)
            conf = st.checkbox("Confirmo apagar a temporada e voltar à abertura")
            if st.button("Reiniciar a temporada", disabled=not conf, use_container_width=True):
                temporada.reiniciar(c.arm, manter_roteiro=manter)
                st.session_state["_aviso"] = "Temporada reiniciada."
                st.rerun()
    with meio:
        avisos = "".join(f"<li>{esc(a)}</li>" for a in c.cfg.avisos)
        erros = "".join(f"<li style='color:#FF8A8A'>{esc(e)}</li>" for e in c.cfg.erros)
        origem = f"versão {c.cfg.versao_roteiro} (editada no app)" if c.cfg.versao_roteiro else "roteiro.yaml (original)"
        corpo = (f"<p style='margin:0 0 8px;font-size:13px'>Roteiro: {origem} · {len(c.cfg.reunioes)} reuniões · {len(c.cfg.eventos)} eventos</p>"
                 + (f"<ul style='margin:0;padding-left:18px;font-size:12px;color:#C3CAD5;line-height:1.5'>{erros}{avisos}</ul>" if (avisos or erros)
                    else "<p class='q' style='margin:0'>Nenhum aviso.</p>"))
        html(painel("Conferência do roteiro", corpo))
        onde = "online (Supabase)" if c.online else "neste servidor (arquivos)"
        html(painel("Onde o estado fica salvo", f"<p style='margin:0;font-size:13px'>{onde}</p>"
                    + ("" if c.online else "<p style='margin:6px 0 0;font-size:12px;color:#F2A93B'>No Streamlit Cloud, arquivos somem quando o app reinicia. "
                       "Configure o Supabase antes de usar com a turma (veja o README).</p>")))
        st.download_button("Exportar a temporada (cópia em arquivo)", data=json.dumps(c.arm.exportar(), ensure_ascii=False, indent=1),
                           file_name="alm-temporada.json", mime="application/json", use_container_width=True)
    with dir_:
        b = c.banco
        dif = checar_identidade(b)
        linhas = [
            ("Ativo = passivo + PL", f"{num(b.ativo, 1)} = {num(b.passivo, 1)} + {num(b.patrimonio, 1)}", abs(dif) < 1e-6),
            ("Caixa não negativo", num(b.caixa, 2), b.caixa >= -1e-9),
            ("Linha de emergência", num(b.emergencia, 2), b.emergencia <= 1e-9),
        ]
        corpo = "".join(f'<div style="display:flex;justify-content:space-between;gap:8px;font-size:12.5px;margin-bottom:8px">'
                        f'<span>{esc(n)}</span><span class="m" style="color:{"#3CC48F" if ok else "#FF8A8A"}">{v}</span></div>'
                        for n, v, ok in linhas)
        html(painel(f"Checagens do motor · T{c.trimestre}", corpo))
        st.caption(f"Estado da temporada: versão {c.versao}.")


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "diretor"):
        return
    aviso_pendente()
    html('<div class="alerta">Não projete esta tela. Ela mostra o roteiro e os eventos ainda não revelados.</div>')
    titulo("Painel do diretor", "Em que ponto a temporada está e qual é o próximo clique")
    _estado(c)
    _secundarias(c)
    _, padrao = senha_diretor()
    aba1, aba2, aba3 = st.tabs(["Reunião", "Ajustar", "Rodada e sistema" + (" ⚠" if padrao or not c.online else "")])
    with aba1:
        _aba_reuniao(c)
    with aba2:
        _aba_ajustar(c)
    with aba3:
        _aba_sistema(c)
