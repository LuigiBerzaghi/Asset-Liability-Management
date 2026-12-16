"""Registro das telas do plano e regra de desbloqueio por nível."""
from __future__ import annotations

from dataclasses import dataclass

from motor.configuracao import Config


@dataclass(frozen=True)
class Tela:
    chave: str
    titulo: str
    grupo: str
    nivel: int | None  # nível em que abre; None = regra especial
    so_diretor: bool = False
    abre_em: str | None = None  # texto fixo para regras especiais
    pergunta: str = ""
    entrega: int = 1  # entrega de desenvolvimento em que a tela fica pronta


TELAS = [
    Tela("visao", "Visão geral", "Leitura", 0, pergunta="Como o banco está, em uma olhada?"),
    Tela("balanco", "Balanço (ALM)", "Leitura", 0, pergunta="O que o banco tem, o que deve e onde estão os descasamentos?"),
    Tela("resultado", "Resultado", "Leitura", 0, pergunta="De onde veio o lucro deste trimestre?"),
    Tela("mercado", "Mercado e cenário", "Leitura", 1, entrega=2,
         pergunta="O que está acontecendo na economia e como isso chega ao banco?"),
    Tela("liquidez", "Liquidez", "Leitura", 2, entrega=3, pergunta="O banco aguenta uma onda de saques?"),
    Tela("risco", "Risco", "Leitura", 2, entrega=3, pergunta="Quanto podemos perder se o mercado andar contra nós?"),
    Tela("eventos", "Eventos", "Decisão", 0, pergunta="O que chegou para o banco decidir neste trimestre?"),
    Tela("operacoes", "Central de operações", "Decisão", 0, so_diretor=True,
         pergunta="Qual operação melhora a posição ou reduz um risco?"),
    Tela("comite", "Comitê da semana", "Decisão", 0, so_diretor=True, pergunta="O que vamos fazer neste trimestre?"),
    Tela("fechamento", "Fechamento do trimestre", "Decisão", 0, pergunta="O que aconteceu depois?"),
    Tela("historico", "Histórico de decisões", "Memória", 0, pergunta="O que decidimos, por quê, e o que aconteceu?"),
    Tela("fichas", "Fichas das reuniões", "Memória", 0, pergunta="Perdi uma reunião, o que preciso saber?"),
    Tela("retrospectiva", "Retrospectiva", "Memória", None, abre_em="R12", entrega=6,
         pergunta="O que aprendemos em três anos de banco?"),
    Tela("laboratorio", "Laboratório", "Memória", None, abre_em="2º sem", entrega=8,
         pergunta="De onde vem esse número?"),
    Tela("diretor", "Painel do diretor", "Bastidores · só diretor", 0, so_diretor=True,
         pergunta="A próxima reunião está pronta?"),
    Tela("roteiro", "Editor do roteiro", "Bastidores · só diretor", 0, so_diretor=True,
         pergunta="A história do semestre ainda faz sentido?"),
    Tela("diario", "Diário do diretor", "Bastidores · só diretor", 0, so_diretor=True,
         pergunta="O que foi ajustado e por quê?"),
    Tela("equipe", "Equipe e cargos", "Bastidores · só diretor", 0, so_diretor=True,
         pergunta="Quem está aqui hoje e quem faz o quê?"),
    Tela("temporadas", "Temporadas", "Bastidores · só diretor", None, so_diretor=True, abre_em="mai–jun", entrega=7,
         pergunta="Qual banco estamos jogando?"),
    Tela("dados", "Dados de mercado", "Bastidores · só diretor", None, so_diretor=True, abre_em="2º sem", entrega=7,
         pergunta="Os dados desta semana estão certos?"),
]
POR_CHAVE = {t.chave: t for t in TELAS}
ENTREGA_ATUAL = 1


def reuniao_que_abre(tela: Tela, cfg: Config) -> str:
    if tela.nivel is None:
        return tela.abre_em or "—"
    r = next((r for r in cfg.reunioes if r.get("nivel", 0) >= tela.nivel), None)
    return f"R{r['numero']}" if r else "—"


def aberta(tela: Tela, nivel: int, n: int) -> bool:
    if tela.chave == "retrospectiva":
        return n >= 12
    if tela.nivel is None:
        return False
    return nivel >= tela.nivel


def pronta(tela: Tela) -> bool:
    return tela.entrega <= ENTREGA_ATUAL
