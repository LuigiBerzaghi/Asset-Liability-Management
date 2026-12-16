"""B6 · Diário do diretor: todo ajuste e mudança de fase, com o motivo."""
from datetime import datetime
from zoneinfo import ZoneInfo

from motor import roteiro

from ..componentes import cabecalho, esc, guarda, html, tabela, titulo
from ..estado import ctx

FUSO = ZoneInfo("America/Sao_Paulo")


def _quando(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).astimezone(FUSO).strftime("%d/%m %H:%M")
    except ValueError:
        return iso


def pagina():
    c = ctx()
    cabecalho(c)
    if not guarda(c, "diario"):
        return
    titulo("Diário do diretor", "O que foi ajustado, quando e por quê · entra na retrospectiva da R12")
    entradas = roteiro.diario(c.arm)
    if not entradas:
        html('<div class="pn"><p style="margin:0;color:#C3CAD5">Nada registrado ainda. Cada avanço, liberação de nível, '
             'ajuste e versão do roteiro aparece aqui.</p></div>')
        return
    linhas = [[f'<span class="m">{_quando(e["em"])}</span>', f'<span class="m">R{e["reuniao"]}</span>',
               f"<strong>{esc(e['acao'])}</strong>", esc(e.get("detalhe") or ""), esc(e.get("motivo") or "—")]
              for e in entradas]
    html(tabela([("Quando", "l"), ("Reunião", "l"), ("Ação", "l"), ("Detalhe", "l"), ("Motivo", "l")], linhas,
                larguras=[11, 8, 18, 41, 22]))
