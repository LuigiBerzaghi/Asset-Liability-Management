"""B5 · Editor do roteiro: reescrever as reuniões que ainda não aconteceram, com versões e simulação."""
from datetime import date

import pandas as pd
import streamlit as st

from motor import roteiro, simulador
from motor.formato import num, pct

from ..componentes import acao, aviso_pendente, cabecalho, esc, guarda, html, painel, tabela, titulo
from ..estado import ctx, data_br

ACOES = {"inserir": "Inserir uma reunião depois desta", "juntar": "Juntar com a reunião seguinte",
         "remover": "Remover esta reunião", "subir": "Trocar com a anterior", "descer": "Trocar com a seguinte"}


def _data(v):
    if not v:
        return None
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        return None


def _salvar(c, novo, motivo, acao_nome, extras=None):
    r = acao(roteiro.salvar_versao, c.cfg, c.arm, c.est, novo, extras, motivo=motivo, acao=acao_nome)
    if r:
        k, avisos = r
        st.session_state["_aviso"] = f"Versão {k} do roteiro salva." + (" Atenção: " + " ".join(avisos) if avisos else "")
        st.session_state["diag"] = {"versao": k, **simulador.diagnostico(c.cfg, c.banco, roteiro.primeira_editavel(c.est))}
        st.rerun()


def _diagnostico(c) -> None:
    diag = st.session_state.get("diag")
    if not diag or diag.get("versao") != c.cfg.versao_roteiro:
        return
    if diag["alertas"]:
        corpo = "".join(f"<li>{esc(a)}</li>" for a in diag["alertas"])
        nome = f"depois da versão {diag['versao']}" if diag["versao"] else "do roteiro original"
        html(painel(f"Simulação {nome} · {len(diag['alertas'])} alerta(s)",
                    f'<ul style="margin:0;padding-left:18px;line-height:1.6;color:#F2C46B">{corpo}</ul>',
                    "border-color:#5A4316"))
    else:
        nome = f"depois da versão {diag['versao']}" if diag["versao"] else "do roteiro original"
        html(painel(f"Simulação {nome}",
                    '<p style="margin:0;color:#3CC48F">Nenhum alerta: o banco aguenta nos três perfis e a dor das reuniões marcadas aparece.</p>'))


def _aba_reunioes(c, lim) -> None:
    passado = [r for r in c.cfg.reunioes if r["numero"] < lim]
    futuro = [r for r in c.cfg.reunioes if r["numero"] >= lim]
    if passado:
        linhas = [[f'<span class="m">R{r["numero"]}</span>', esc(data_br(r.get("data")) or "—"), esc(r.get("aula", "")),
                   pct(r["cdi"])] for r in passado]
        with st.expander(f"Reuniões que já aconteceram ({len(passado)}) · travadas"):
            html(tabela([("R", "l"), ("Data", "l"), ("Aula", "l"), ("CDI", "r")], linhas, larguras=[8, 14, 62, 16]))
    if not futuro:
        st.info("Não há reuniões futuras para editar.")
        return
    df = pd.DataFrame([{
        "R": r["numero"], "Data": pd.to_datetime(_data(r.get("data"))), "Nível": int(r.get("nivel", 0)), "Aula": r.get("aula", ""),
        "Abertura (a dor)": r.get("abertura", "") or "", "Pergunta-gatilho": r.get("pergunta", "") or "",
        "CDI %": round(float(r["cdi"]) * 100, 4), "Copom": r.get("copom", "") or "",
        "Focus": (r.get("focus") or {}).get("texto", ""),
        "CDI esperado %": round(float((r.get("focus") or {}).get("cdi_esperado", r["cdi"])) * 100, 4),
        "Dor": bool(r.get("dor")), "Material (link)": r.get("material", "") or "",
    } for r in futuro])
    st.caption("Edite direto nas células. A coluna CDI % é o rumo dos juros: mude várias reuniões de uma vez. "
               "Eventos ficam na aba Eventos; inserir, juntar ou remover reuniões, na aba Estrutura.")
    editado = st.data_editor(
        df, hide_index=True, use_container_width=True, num_rows="fixed", key=f"ed_{c.cfg.versao_roteiro}_{lim}",
        column_config={
            "R": st.column_config.NumberColumn(disabled=True, width="small"),
            "Data": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Nível": st.column_config.NumberColumn(min_value=0, max_value=4, step=1, width="small"),
            "Aula": st.column_config.TextColumn(width="large", required=True),
            "CDI %": st.column_config.NumberColumn(min_value=0.5, max_value=60.0, step=0.25, format="%.2f"),
            "CDI esperado %": st.column_config.NumberColumn(min_value=0.5, max_value=60.0, step=0.25, format="%.2f"),
            "Dor": st.column_config.CheckboxColumn(help="Marque nas reuniões em que a margem precisa cair (a simulação confere)."),
        })
    html('<p class="h" style="margin-top:8px">Rumo dos juros · CDI do roteiro por reunião (%)</p>')
    st.line_chart(pd.DataFrame({"CDI do roteiro (%)": [r["cdi"] * 100 for r in passado] + list(editado["CDI %"])},
                               index=pd.Index([r["numero"] for r in passado + futuro], name="Reunião")), height=180)
    motivo = st.text_input("Motivo da mudança", key="mot_tab", placeholder="ex.: semestre começou duas semanas depois")
    if st.button("Salvar versão nova", type="primary"):
        novas = []
        for r, (_, linha) in zip(futuro, editado.iterrows()):
            d = linha["Data"]
            novo = {**r, "nivel": int(linha["Nível"]), "aula": str(linha["Aula"] or "").strip(),
                    "cdi": round(float(linha["CDI %"]) / 100, 6), "copom": str(linha["Copom"] or "")}
            for campo, col in (("abertura", "Abertura (a dor)"), ("pergunta", "Pergunta-gatilho"),
                               ("material", "Material (link)")):
                v = str(linha[col] or "").strip()
                if v:
                    novo[campo] = v
                else:
                    novo.pop(campo, None)
            novo["data"] = pd.Timestamp(d).date().isoformat() if d is not None and not pd.isna(d) else None
            if not novo["data"]:
                novo.pop("data")
            ftexto = str(linha["Focus"] or "").strip()
            if ftexto:
                novo["focus"] = {"texto": ftexto, "cdi_esperado": round(float(linha["CDI esperado %"]) / 100, 6)}
            else:
                novo.pop("focus", None)
            if bool(linha["Dor"]):
                novo["dor"] = True
            else:
                novo.pop("dor", None)
            novas.append(novo)
        _salvar(c, passado + novas, motivo, "Roteiro editado")


def _aba_eventos(c, lim) -> None:
    futuro = [r for r in c.cfg.reunioes if r["numero"] >= lim]
    if not futuro:
        st.info("Não há reuniões futuras.")
        return
    ids = list(c.cfg.eventos)
    nome = lambda e: f"{c.cfg.eventos[e]['titulo']} · nível {c.cfg.eventos[e].get('nivel', 0)}"  # noqa: E731
    st.caption("Eventos de decisão chegam antes da votação; choques só aparecem no fechamento. "
               "Para escrever um evento novo, use Ajustar no Painel do diretor.")
    with st.form("f_eventos"):
        escolhas = {}
        for r in futuro:
            a, b, d = st.columns([0.6, 2, 2], vertical_alignment="bottom")
            a.markdown(f"**R{r['numero']}**")
            escolhas[r["numero"]] = (
                b.multiselect("Decisão", ids, default=[e for e in r.get("dilemas", []) if e in ids], format_func=nome,
                              key=f"dil_{r['numero']}_{c.cfg.versao_roteiro}"),
                d.multiselect("Choque", ids, default=[e for e in r.get("choques", []) if e in ids], format_func=nome,
                              key=f"cho_{r['numero']}_{c.cfg.versao_roteiro}"))
        motivo = st.text_input("Motivo da mudança", key="mot_ev")
        if st.form_submit_button("Salvar versão nova", type="primary"):
            novo = [{**r, "dilemas": list(escolhas[r["numero"]][0]), "choques": list(escolhas[r["numero"]][1])}
                    if r["numero"] in escolhas else r for r in c.cfg.reunioes]
            _salvar(c, novo, motivo, "Eventos do roteiro editados")


def _aba_estrutura(c, lim_estr) -> None:
    candidatas = [r["numero"] for r in c.cfg.reunioes if r["numero"] >= lim_estr]
    if not candidatas:
        st.info("Não há reuniões futuras para reorganizar.")
        return
    st.caption(f"A temporada tem {len(c.cfg.reunioes)} reuniões. A reunião de hoje não pode ser removida nem movida; "
               f"a partir da R{lim_estr}, tudo pode mudar.")
    with st.form("f_estrutura"):
        a, b = st.columns([1, 2])
        n = a.selectbox("Reunião", candidatas, format_func=lambda k: f"R{k} · {c.cfg.reuniao(k)['aula'][:40]}")
        o_que = b.radio("O que fazer", list(ACOES), format_func=ACOES.get)
        motivo = st.text_input("Motivo", key="mot_est", placeholder="ex.: perdemos uma semana por feriado")
        if st.form_submit_button("Aplicar", type="primary"):
            lim = lim_estr
            fn = {"inserir": lambda: roteiro.inserir_apos(c.cfg.reunioes, n, lim),
                  "juntar": lambda: roteiro.juntar(c.cfg.reunioes, n, lim),
                  "remover": lambda: roteiro.remover(c.cfg.reunioes, n, lim),
                  "subir": lambda: roteiro.mover(c.cfg.reunioes, n, -1, lim),
                  "descer": lambda: roteiro.mover(c.cfg.reunioes, n, 1, lim)}[o_que]
            novo = acao(fn)
            if novo:
                nomes = {"inserir": "Reunião inserida", "juntar": "Reuniões juntadas", "remover": "Reunião removida",
                         "subir": "Reuniões trocadas de lugar", "descer": "Reuniões trocadas de lugar"}
                _salvar(c, novo, motivo, nomes[o_que])


def _aba_simular(c, lim) -> None:
    st.caption("Roda as reuniões que faltam a partir do banco de hoje, com três comportamentos de turma. Não salva nada.")
    html("""<ul style="margin:0 0 10px;padding-left:18px;font-size:13px;color:#C3CAD5;line-height:1.6">
    <li><strong>Parada:</strong> não decide nada; o caixa devolvido pelos empréstimos fica parado.</li>
    <li><strong>Cautelosa:</strong> aceita os pedidos que cabem no caixa, guarda 10% dos depósitos em caixa e aplica o resto na interbancária (nível 1+).</li>
    <li><strong>Arriscada:</strong> aceita os créditos, ignora a concorrência e empresta todo o caixa acima de 3% dos depósitos.</li></ul>""")
    if st.button("Simular o que falta", type="primary"):
        st.session_state["diag"] = {"versao": c.cfg.versao_roteiro, **simulador.diagnostico(c.cfg, c.banco, lim)}
        st.rerun()
    diag = st.session_state.get("diag")
    if not diag or diag.get("versao") != c.cfg.versao_roteiro:
        return
    perfis = diag["perfis"]
    idx = pd.Index([l["n"] for l in perfis["parada"] if "erro" not in l], name="Reunião")

    def serie(chave):
        return pd.DataFrame({simulador.PERFIS[p]: [l[chave] for l in ls if "erro" not in l][:len(idx)]
                             for p, ls in perfis.items()}, index=idx)
    a, b = st.columns(2)
    with a:
        html('<p class="h">Patrimônio líquido (R$ mi)</p>')
        st.line_chart(serie("pl"), height=220)
    with b:
        html('<p class="h">Margem do trimestre (R$ mi)</p>')
        st.line_chart(serie("margem"), height=220)
    linhas = []
    for p, ls in perfis.items():
        ok = [l for l in ls if "erro" not in l]
        if not ok:
            continue
        linhas.append([simulador.PERFIS[p], num(ok[-1]["pl"], 1), num(sum(l["lucro"] for l in ok), 2),
                       num(min(l["liquidez"] for l in ok), 1), num(max(l["emergencia"] for l in ok), 1)])
    html(tabela([("Perfil", "l"), ("PL no fim", "r"), ("Lucro somado", "r"), ("Menor liquidez", "r"), ("Maior uso da emergência", "r")],
                linhas, larguras=[28, 16, 18, 18, 20]))


def _aba_versoes(c) -> None:
    vs = roteiro.versoes(c.arm)
    st.caption("Voltar a uma versão muda só as reuniões que ainda não aconteceram; o passado fica como está. "
               "Voltar também vira uma versão nova, então nada se perde.")
    if st.button("Voltar ao roteiro original (arquivo)", disabled=not vs):
        r = acao(roteiro.restaurar, c.cfg, c.arm, c.est, 0, motivo="voltar ao original")
        if r:
            st.session_state["_aviso"] = f"Roteiro original restaurado (versão {r[0]})."
            st.rerun()
    if not vs:
        st.info("Nenhuma versão editada ainda. O jogo usa o roteiro.yaml.")
        return
    for v in vs:
        ativa = v["versao"] == c.cfg.versao_roteiro
        with st.container(border=True):
            a, b = st.columns([5, 1], vertical_alignment="center")
            quando = v["criado_em"][:16].replace("T", " ")
            mud = "; ".join(v.get("mudancas") or []) or "—"
            a.markdown(f"**Versão {v['versao']}**{' · ativa' if ativa else ''} · {v.get('acao') or ''} · "
                       f"{v['n_reunioes']} reuniões · na R{v.get('reuniao_atual')} · {quando} UTC  \n"
                       f"<span style='color:#9AA4B2;font-size:12.5px'>Motivo: {esc(v.get('motivo') or '—')} · {esc(mud)}</span>",
                       unsafe_allow_html=True)
            if not ativa and b.button("Voltar a esta", key=f"rest_{v['versao']}"):
                r = acao(roteiro.restaurar, c.cfg, c.arm, c.est, v["versao"], motivo=f"voltar à versão {v['versao']}")
                if r:
                    st.session_state["_aviso"] = f"Versão {v['versao']} restaurada como versão {r[0]}."
                    st.rerun()


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "roteiro"):
        return
    aviso_pendente()
    lim, lim_estr = roteiro.primeira_editavel(c.est), roteiro.primeira_estrutural(c.est)
    origem = f"versão {c.cfg.versao_roteiro}" if c.cfg.versao_roteiro else "roteiro original"
    titulo("Editor do roteiro", "Reescreva a história das reuniões que ainda não aconteceram",
           f'<span class="m">{origem} · editável a partir da R{lim}</span>')
    html('<div class="alerta">Não projete esta tela. Ela mostra o futuro do roteiro.</div>')
    if c.cfg.erros:
        st.error("O roteiro atual tem erros: " + "; ".join(c.cfg.erros))
    _diagnostico(c)
    abas = st.tabs(["Reuniões", "Eventos", "Estrutura", "Simular", "Versões"])
    with abas[0]:
        _aba_reunioes(c, lim)
    with abas[1]:
        _aba_eventos(c, lim)
    with abas[2]:
        _aba_estrutura(c, lim_estr)
    with abas[3]:
        _aba_simular(c, lim)
    with abas[4]:
        _aba_versoes(c)
