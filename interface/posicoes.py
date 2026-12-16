"""Descrição das posições do balanço para as telas."""
from __future__ import annotations

from motor.formato import num, pct
from motor.modelos import Banco


def nomes(b: Banco) -> dict[str, str]:
    n = {e.id: e.nome for e in b.emprestimos}
    n.update({t.id: t.nome for t in b.titulos})
    n.update({"interbancaria": "Aplicação interbancária", "depositos": "Depósitos"})
    return n


def _prazo_emprestimo(e) -> str:
    tri = e.trimestres_restantes
    base = f"{tri // 4} ano{'s' if tri // 4 != 1 else ''}" if tri % 4 == 0 else f"{tri} trimestres"
    if e.amortizacao == "linear":
        return f"{base} · devolve {num(e.saldo / tri)} por tri"
    return f"{base} · devolve tudo no fim"


def ativo(b: Banco, nivel: int) -> list[dict]:
    linhas = [{"id": "caixa", "nome": "Caixa", "valor": b.caixa, "idx": "sem", "rem": "não rende", "prazo": "imediato"}]
    if b.interbancaria > 0:
        linhas.append({"id": "interbancaria", "nome": "Aplicação interbancária", "valor": b.interbancaria, "idx": "cdi",
                       "rem": "100% do CDI", "prazo": "1 dia"})
    for t in b.titulos:
        congelada = " · congelada" if nivel < t.negociavel_nivel else ""
        linhas.append({"id": t.id, "nome": t.nome, "valor": t.valor, "idx": "selic", "rem": "Selic",
                       "prazo": f"vence no T{t.vencimento}{congelada}"})
    for e in b.emprestimos:
        rem = pct(e.taxa) if e.indexador == "pre" else f"CDI + {pct(e.taxa)}"
        linhas.append({"id": e.id, "nome": e.nome, "valor": e.saldo, "idx": e.indexador, "rem": rem,
                       "prazo": _prazo_emprestimo(e)})
    return linhas


def passivo(b: Banco) -> list[dict]:
    linhas = [
        {"id": "depositos", "nome": "Depósitos", "valor": b.depositos, "idx": "cdi",
         "rem": f"{num(b.taxa_depositos * 100, 0)}% do CDI", "prazo": "resgate a qualquer momento"},
        {"id": "outras", "nome": "Outras obrigações", "valor": b.outras_obrigacoes, "idx": "sem",
         "rem": f"custo fixo de {num(b.custo_fixo_anual, 1)}/ano", "prazo": "—"},
    ]
    if b.emergencia > 1e-9:
        linhas.append({"id": "emergencia", "nome": "Linha de emergência", "valor": b.emergencia, "idx": "cdi",
                       "rem": "CDI + 4% a.a.", "prazo": "devolvida quando sobra caixa"})
    return linhas
