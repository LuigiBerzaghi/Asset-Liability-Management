"""Telas de entregas futuras: mostram o cadeado ou o aviso de construção."""
from ..componentes import cabecalho, guarda
from ..estado import ctx


def fabrica(chave: str):
    def pagina():
        c = ctx()
        cabecalho(c)
        guarda(c, chave)
    pagina.__name__ = f"pagina_{chave}"
    return pagina
