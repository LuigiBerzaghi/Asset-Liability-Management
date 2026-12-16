"""Estruturas de dados do banco fictício.

Valores monetários em R$ milhões. Taxas em fração ao ano (0,17 = 17% a.a.).
Simplificação da simulação: juros do trimestre = taxa anual ÷ 4.
"""
from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field


@dataclass
class Emprestimo:
    id: str
    nome: str
    saldo: float
    indexador: str  # "pre" ou "cdi"
    taxa: float  # pre: taxa ao ano; cdi: spread ao ano sobre o CDI
    trimestres_restantes: int
    amortizacao: str = "linear"  # "linear" (parcelas iguais de principal) ou "final"
    origem: int = 0  # trimestre em que entrou no balanço

    def taxa_anual(self, cdi: float) -> float:
        return self.taxa if self.indexador == "pre" else cdi + self.taxa

    def amortizacao_do_trimestre(self) -> float:
        if self.trimestres_restantes <= 0:
            return 0.0
        if self.amortizacao == "linear":
            return self.saldo / self.trimestres_restantes
        return self.saldo if self.trimestres_restantes == 1 else 0.0


@dataclass
class Titulo:
    """Título público. No nível 0 só existe a LFT herdada, congelada."""
    id: str
    nome: str
    tipo: str  # "LFT"
    valor: float
    vencimento: int  # trimestre em que vence
    negociavel_nivel: int = 1


@dataclass
class Banco:
    trimestre: int  # último trimestre fechado (0 = abertura)
    caixa: float
    interbancaria: float
    emprestimos: list[Emprestimo]
    titulos: list[Titulo]
    depositos: float
    taxa_depositos: float  # fração do CDI paga aos depósitos (0,90 = 90%)
    outras_obrigacoes: float
    custo_fixo_anual: float
    patrimonio: float
    cdi: float  # CDI do último trimestre
    concorrencia: float = 0.90  # fração do CDI paga pela concorrência
    emergencia: float = 0.0  # linha de emergência (empréstimo caro tomado quando o caixa fica negativo)

    # ---- totais ----
    @property
    def total_emprestimos(self) -> float:
        return sum(e.saldo for e in self.emprestimos)

    @property
    def total_titulos(self) -> float:
        return sum(t.valor for t in self.titulos)

    @property
    def ativo(self) -> float:
        return self.caixa + self.interbancaria + self.total_emprestimos + self.total_titulos

    @property
    def passivo(self) -> float:
        return self.depositos + self.outras_obrigacoes + self.emergencia

    def copia(self) -> "Banco":
        return copy.deepcopy(self)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Banco":
        d = dict(d)
        d["emprestimos"] = [Emprestimo(**e) for e in d.get("emprestimos", [])]
        d["titulos"] = [Titulo(**t) for t in d.get("titulos", [])]
        return cls(**d)


@dataclass
class ResultadoTrimestre:
    trimestre: int
    cdi: float
    receitas: dict[str, float] = field(default_factory=dict)  # por posição
    despesas: dict[str, float] = field(default_factory=dict)
    custos: float = 0.0
    margem: float = 0.0
    resultado_mercado: float = 0.0
    perdas_credito: float = 0.0
    lucro: float = 0.0
    amortizacoes: float = 0.0
    vencimentos_titulos: float = 0.0
    saques: float = 0.0
    saques_pct: float = 0.0
    emergencia_tomada: float = 0.0
    emergencia_devolvida: float = 0.0
    alertas: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "ResultadoTrimestre":
        campos = cls.__dataclass_fields__
        return cls(**{k: v for k, v in d.items() if k in campos})
