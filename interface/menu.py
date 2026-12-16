"""Menu lateral com o nível em que cada tela abre."""
from __future__ import annotations

import streamlit as st

from .componentes import html
from .estado import Ctx
from .telas import TELAS, aberta, reuniao_que_abre


def desenhar(c: Ctx, paginas: dict) -> None:
    with st.sidebar:
        html("""<div style="padding:4px 4px 10px"><div class="marca">PUC FINANCE · ASSET MGMT</div>
        <div style="font-size:15px;font-weight:700;margin-top:4px">Asset Liability Management</div>
        <div style="font-size:12px;color:#9AA4B2">Banco fictício · R$ 100 mi</div></div>""")
        grupo_atual = None
        for tela in TELAS:
            if tela.so_diretor and not c.diretor:
                continue
            if tela.grupo != grupo_atual:
                grupo_atual = tela.grupo
                html(f'<p class="h" style="margin:12px 0 2px 6px">{grupo_atual}</p>')
            livre = aberta(tela, c.nivel, c.n) or (tela.so_diretor and tela.nivel == 0)
            if livre:
                st.page_link(paginas[tela.chave], label=tela.titulo)
            else:
                st.page_link(paginas[tela.chave], label=f"{tela.titulo} · {reuniao_que_abre(tela, c.cfg)}",
                             icon=":material/lock:")
        salvo = f"fechamento T{c.trimestre}" if c.trimestre else "abertura"
        fase = "—" if c.encerrada else f"R{c.n} · " + {"pronta": "pronta", "andamento": "ao vivo", "fechada": "encerrada"}[c.fase]
        onde = "ensaio (nada é salvo)" if c.ensaio else ("online" if c.online else "neste servidor")
        html(f"""<div style="border-top:1px solid #222A35;margin-top:16px;padding:12px 6px 0;font-size:12px;color:#9AA4B2;line-height:1.8">
        Reunião: <span class="m" style="color:#E7EAF0">{fase}</span><br>
        Estado salvo: <span class="m" style="color:#E7EAF0">{salvo}</span> · {onde}</div>""")
