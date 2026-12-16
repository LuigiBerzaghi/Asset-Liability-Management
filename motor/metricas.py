"""Números que as telas mostram, calculados a partir do banco."""
from __future__ import annotations

from .modelos import Banco
from .simulacao import ErroOperacao, aplicar_operacao


def por_indexador(b: Banco) -> dict:
    pre = sum(e.saldo for e in b.emprestimos if e.indexador == "pre")
    cdi = sum(e.saldo for e in b.emprestimos if e.indexador == "cdi") + b.total_titulos + b.interbancaria
    return {
        "ativo": {"pre": pre, "cdi": cdi, "ipca": 0.0, "sem": b.caixa},
        "passivo": {"cdi": b.depositos + b.emergencia, "pre": 0.0, "ipca": 0.0, "sem": b.outras_obrigacoes, "pl": b.patrimonio},
    }


def liquidez_imediata(b: Banco) -> float:
    return b.caixa + b.interbancaria


def margem_prevista(b: Banco, cdi: float | None = None) -> dict:
    """Margem do próximo trimestre às taxas de hoje, por posição."""
    cdi = b.cdi if cdi is None else cdi
    receitas = {e.id: e.saldo * e.taxa_anual(cdi) / 4 for e in b.emprestimos}
    for t in b.titulos:
        receitas[t.id] = t.valor * cdi / 4
    if b.interbancaria > 0:
        receitas["interbancaria"] = b.interbancaria * cdi / 4
    despesas = {"depositos": b.depositos * b.taxa_depositos * cdi / 4}
    if b.emergencia > 0:
        from .simulacao import SPREAD_EMERGENCIA
        despesas["emergencia"] = b.emergencia * (cdi + SPREAD_EMERGENCIA) / 4
    custos = b.custo_fixo_anual / 4
    margem = sum(receitas.values()) - sum(despesas.values()) - custos
    return {"receitas": receitas, "despesas": despesas, "custos": custos, "margem": margem}


def taxa_media_emprestimos(b: Banco, cdi: float | None = None) -> float:
    cdi = b.cdi if cdi is None else cdi
    total = b.total_emprestimos
    if total <= 0:
        return 0.0
    return sum(e.saldo * e.taxa_anual(cdi) for e in b.emprestimos) / total


def spread(b: Banco) -> dict:
    recebe = taxa_media_emprestimos(b)
    paga = b.taxa_depositos * b.cdi
    return {"recebe": recebe, "paga": paga, "spread": recebe - paga}


def alavancagem(b: Banco) -> float:
    return b.patrimonio / b.ativo if b.ativo else 0.0


def vencimentos_proximo_trimestre(b: Banco) -> float:
    return sum(e.amortizacao_do_trimestre() for e in b.emprestimos)


def roe_12m(lucros: list[float], patrimonios: list[float]) -> float | None:
    """ROE dos últimos 4 trimestres: lucro ÷ patrimônio médio."""
    if len(lucros) < 4 or not patrimonios:
        return None
    pm = sum(patrimonios[-5:]) / len(patrimonios[-5:])
    return sum(lucros[-4:]) / pm if pm else None


def resumo(b: Banco) -> dict:
    mp = margem_prevista(b)
    return {
        "ativo": b.ativo,
        "passivo": b.passivo,
        "patrimonio": b.patrimonio,
        "liquidez": liquidez_imediata(b),
        "margem_12m": mp["margem"] * 4,
        "alavancagem": alavancagem(b),
        "emprestimos": b.total_emprestimos,
    }


def antes_depois(b: Banco, operacoes: list[dict], cdi: float | None = None) -> dict:
    """Mostra o efeito das operações sem rodar o trimestre."""
    depois = b.copia()
    erro = None
    try:
        for op in operacoes:
            aplicar_operacao(depois, op, b.trimestre + 1)
    except ErroOperacao as e:
        erro = str(e)
        depois = b.copia()
    if cdi is not None:
        b = b.copia()
        b.cdi = cdi
        depois.cdi = cdi
    return {"antes": resumo(b), "depois": resumo(depois), "erro": erro}
