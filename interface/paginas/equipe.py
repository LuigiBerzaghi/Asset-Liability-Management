"""B2 · Equipe e cargos (nível 0: só presença; cargos começam na R5)."""
import streamlit as st

from ..componentes import cabecalho, guarda, html, painel, tabela, titulo
from ..estado import ctx

CONFIGURACAO = [
    ("2", "ALM + Risco · Macro + Trader"), ("3", "Macro · ALM + Risco · Trader"),
    ("4", "os 4 obrigatórios: Macro, ALM, Trader, Risco"), ("5", "+ Relator"),
    ("6", "+ Analista de Crédito (sai do ALM)"), ("7", "+ Analista de Captação (sai do ALM)"),
    ("8 ou mais", "+ Analista de Liquidez (sai do Risco) ou duplas por cargo"),
]


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "equipe"):
        return
    titulo("Equipe e cargos", "Quem está aqui hoje e quem faz o quê")
    eq = c.arm.equipe()
    esq, dir_ = st.columns([1, 1.4], gap="medium")
    with esq:
        with st.container(border=True):
            html('<p class="h">Membros da célula</p>')
            novo = st.text_input("Adicionar membro", placeholder="Nome")
            if st.button("Adicionar") and novo.strip():
                if novo.strip() not in eq["membros"]:
                    eq["membros"].append(novo.strip())
                    c.arm.salvar_equipe(eq)
                st.rerun()
            for m in list(eq["membros"]):
                a, b = st.columns([4, 1], vertical_alignment="center")
                a.write(m)
                if b.button("Remover", key=f"rm_m_{m}"):
                    eq["membros"].remove(m)
                    c.arm.salvar_equipe(eq)
                    st.rerun()
    with dir_:
        if c.encerrada:
            html(painel("Presença", "<p class='q'>A temporada acabou.</p>"))
        else:
            with st.container(border=True):
                html(f'<p class="h">Presença na R{c.n}</p>')
                if not eq["membros"]:
                    st.caption("Adicione os membros para marcar a presença.")
                presentes = set(c.reuniao.get("presentes", []))
                novos = {m for m in eq["membros"] if st.checkbox(m, value=m in presentes, key=f"pres_{c.n}_{m}")}
                if novos != presentes:
                    c.reuniao["presentes"] = sorted(novos)
                    c.salvar_reuniao()
                st.markdown(f"**{len(novos)} presentes**")
        if c.nivel < 2:
            html(painel("Cargos", "<p style='margin:0;color:#C3CAD5;line-height:1.5'>Da R1 à R4 todos aprendem o banco juntos. "
                                  "Os cargos começam na R5, com rotação na R9. Trader e Analista de Risco nunca são a mesma pessoa.</p>"))
        else:
            html(painel("Cargos", "<p class='q'>Em construção · entrega 3.</p>"))
        html(painel("Configuração por número de pessoas · plano anual",
                    tabela([("Pessoas", "l"), ("Cargos", "l")], [[a, b] for a, b in CONFIGURACAO], larguras=[18, 82])))
