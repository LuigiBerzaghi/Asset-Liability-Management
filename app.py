"""Asset Liability Management · ponto de entrada do Streamlit.

Rodar:  streamlit run app.py
"""
import streamlit as st

from interface import estado, menu, navegacao, tema
from interface.paginas import (balanco, comite, diario, diretor, editor, entrada, equipe, eventos, fechamento,
                               fichas, historico, operacoes, outras, resultado, visao)
from interface.telas import TELAS

st.set_page_config(page_title="Asset Liability Management", page_icon=":material/account_balance:",
                   layout="wide", initial_sidebar_state="expanded")
tema.aplicar()

FUNCOES = {
    "visao": visao.pagina, "balanco": balanco.pagina, "resultado": resultado.pagina,
    "eventos": eventos.pagina, "operacoes": operacoes.pagina, "comite": comite.pagina,
    "fechamento": fechamento.pagina, "historico": historico.pagina, "fichas": fichas.pagina,
    "diretor": diretor.pagina, "equipe": equipe.pagina, "roteiro": editor.pagina, "diario": diario.pagina,
}

paginas = {
    t.chave: st.Page(FUNCOES.get(t.chave) or outras.fabrica(t.chave), title=t.titulo, url_path=t.chave,
                     default=t.chave == "visao")
    for t in TELAS
}
navegacao.PAGINAS.clear()
navegacao.PAGINAS.update(paginas)

if st.session_state.get("modo") is None:
    pg = st.navigation([st.Page(entrada.pagina, title="Entrada", url_path="entrada")], position="hidden")
else:
    menu.desenhar(estado.ctx(), paginas)
    pg = st.navigation(list(paginas.values()), position="hidden")
pg.run()
