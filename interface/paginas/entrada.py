"""E1 · Entrada: observador por link, diretor com senha."""
import hmac

import streamlit as st

from ..componentes import html
from ..estado import ctx, data_br, senha_diretor


def pagina():
    c = ctx()
    if c.encerrada:
        prox = "Temporada encerrada"
    elif c.fase == "andamento":
        prox = f"R{c.n} ao vivo agora"
    elif c.fase == "fechada":
        prox = f"R{c.n} encerrada"
    else:
        data = data_br(c.rot.get("data"))
        prox = f"Próxima reunião: R{c.n}" + (f" · {data}" if data else "")
    esq, dir_ = st.columns([1.1, 1], gap="large", vertical_alignment="center")
    with esq:
        html(f"""<div style="padding:60px 0 0">
        <div class="marca" style="font-size:12px">PUC FINANCE · ASSET MANAGEMENT</div>
        <h1 style="margin:12px 0 0;font-size:40px;font-weight:700;line-height:1.1;padding:0">Asset Liability Management</h1>
        <p style="margin:14px 0 0;font-size:16px;line-height:1.55;color:#C3CAD5">Simulação de uma mesa de ALM. Um banco fictício de R$ 100 milhões,
        uma reunião por semana, um trimestre do banco por reunião.</p>
        <div class="m" style="display:flex;flex-wrap:wrap;gap:8px;margin-top:16px;font-size:12px">
        <span style="border:1px solid #2E3846;border-radius:3px;padding:5px 10px">Temporada 1</span>
        <span style="border:1px solid #2E3846;border-radius:3px;padding:5px 10px">{prox}</span>
        <span style="border:1px solid #4A3A1C;border-radius:3px;padding:5px 10px;color:#F2A93B">Nível {c.nivel}</span></div></div>""")
    with dir_:
        st.write("")
        with st.container(border=True):
            html('<p class="h" style="color:#5AA9FF">Participante</p><strong style="font-size:18px">Entrar como observador</strong>'
                 '<p style="color:#C3CAD5;margin:6px 0 10px">Veja o banco, o histórico e as fichas. Só leitura: o que ainda não foi revelado não aparece.</p>')
            if st.button("Entrar como observador", type="primary", use_container_width=True):
                st.session_state["modo"] = "observador"
                st.rerun()
        with st.container(border=True):
            html('<p class="h" style="color:#F2A93B">Diretor</p><strong style="font-size:18px">Entrar como diretor</strong>')
            senha = st.text_input("Senha do diretor", type="password")
            if st.button("Entrar como diretor", use_container_width=True):
                certa, _ = senha_diretor()
                if hmac.compare_digest(senha.encode(), certa.encode()):
                    st.session_state["modo"] = "diretor"
                    st.rerun()
                else:
                    st.error("Senha errada.")
        html('<p style="font-size:12px;color:#7F8A99">Cenário fictício e dados públicos. Nenhum dado de instituição real.</p>')
