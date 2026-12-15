"""Motor da simulação: regras financeiras em Python puro, sem interface."""
from .modelos import Banco, Emprestimo, ResultadoTrimestre, Titulo
from .simulacao import ErroOperacao, OPERACOES_SUPORTADAS, aplicar_operacao, checar_identidade, rodar_trimestre

__all__ = [
    "Banco", "Emprestimo", "ResultadoTrimestre", "Titulo",
    "ErroOperacao", "OPERACOES_SUPORTADAS", "aplicar_operacao", "checar_identidade", "rodar_trimestre",
]
