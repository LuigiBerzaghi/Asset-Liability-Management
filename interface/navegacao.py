"""Páginas registradas pelo app.py, para as telas poderem linkar umas às outras."""
PAGINAS: dict = {}


def pagina(chave: str):
    return PAGINAS.get(chave)
