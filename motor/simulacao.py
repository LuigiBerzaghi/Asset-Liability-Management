"""Regras financeiras: aplicar operações e rodar um trimestre.

Ordem de um trimestre:
1. operações aprovadas entram no começo do trimestre;
2. juros do trimestre com o CDI revelado (taxa anual ÷ 4);
3. empréstimos pagam juros e amortização em caixa;
4. LFT e aplicação interbancária acumulam juros no próprio valor (pagam só no fim);
5. depósitos acumulam juros no saldo (como um CDB);
6. custos fixos saem do caixa;
7. saques e calotes do trimestre;
8. lucro = margem financeira + resultado de mercado − perdas de crédito;
9. se o caixa ficar negativo, o banco resgata a interbancária e, se ainda faltar,
   toma a linha de emergência (CDI + 4% a.a.), que paga juros e é devolvida
   automaticamente quando sobra caixa acima de 5% dos depósitos.
"""
from __future__ import annotations

from .modelos import Banco, Emprestimo, ResultadoTrimestre

TOLERANCIA = 1e-6
SPREAD_EMERGENCIA = 0.04  # hipótese: linha de emergência custa CDI + 4% a.a.
FOLGA_DEVOLUCAO = 0.05  # devolve a linha só com o caixa que passar de 5% dos depósitos
OPERACOES_SUPORTADAS = {"credito", "taxa_depositos", "aplicar_interbancaria", "resgatar_interbancaria"}


class ErroOperacao(ValueError):
    """Operação impossível de executar (falta caixa, valor inválido...)."""


def aplicar_operacao(banco: Banco, op: dict, trimestre: int) -> None:
    tipo = op.get("tipo")
    if tipo == "credito":
        valor = float(op["valor"])
        if valor <= 0:
            raise ErroOperacao("O valor do crédito precisa ser positivo.")
        if valor > banco.caixa + TOLERANCIA:
            raise ErroOperacao(
                f"Falta caixa: o banco tem {banco.caixa:.2f} e o crédito pede {valor:.2f}."
            )
        trimestres = int(op["trimestres"])
        if trimestres < 1:
            raise ErroOperacao("O prazo precisa ser de pelo menos 1 trimestre.")
        indexador = op.get("indexador", "pre")
        if indexador not in ("pre", "cdi"):
            raise ErroOperacao("Indexador do crédito deve ser 'pre' ou 'cdi'.")
        banco.caixa -= valor
        banco.emprestimos.append(
            Emprestimo(
                id=op.get("id") or f"credito-T{trimestre}-{len(banco.emprestimos)}",
                nome=op.get("nome", "Crédito novo"),
                saldo=valor,
                indexador=indexador,
                taxa=float(op["taxa"]),
                trimestres_restantes=trimestres,
                amortizacao=op.get("amortizacao", "linear"),
                origem=trimestre,
            )
        )
    elif tipo == "taxa_depositos":
        pct = float(op["pct_cdi"])
        if not 0.5 <= pct <= 1.5:
            raise ErroOperacao("A taxa dos depósitos deve ficar entre 50% e 150% do CDI.")
        banco.taxa_depositos = pct
    elif tipo == "aplicar_interbancaria":
        valor = float(op["valor"])
        if valor <= 0 or valor > banco.caixa + TOLERANCIA:
            raise ErroOperacao(f"Não há caixa suficiente para aplicar {valor:.2f}.")
        banco.caixa -= valor
        banco.interbancaria += valor
    elif tipo == "resgatar_interbancaria":
        valor = float(op["valor"])
        if valor <= 0 or valor > banco.interbancaria + TOLERANCIA:
            raise ErroOperacao(f"Não há {valor:.2f} aplicados para resgatar.")
        banco.interbancaria -= valor
        banco.caixa += valor
    else:
        raise ErroOperacao(f"A operação '{tipo}' ainda não existe no motor.")


def checar_identidade(banco: Banco) -> float:
    """Ativo − (passivo + patrimônio). Deve ser zero."""
    return banco.ativo - (banco.passivo + banco.patrimonio)


def rodar_trimestre(
    banco: Banco,
    cdi: float,
    operacoes: list[dict] = (),
    choques: list[dict] = (),
    concorrencia: float | None = None,
    sensibilidade_saque: float = 0.4,
) -> tuple[Banco, ResultadoTrimestre]:
    """Devolve o banco no fim do trimestre e o resultado. Não altera o banco recebido."""
    b = banco.copia()
    t = b.trimestre + 1
    res = ResultadoTrimestre(trimestre=t, cdi=cdi)

    for op in operacoes:
        aplicar_operacao(b, op, t)
    if concorrencia is not None:
        b.concorrencia = concorrencia

    # empréstimos: juros e amortização em caixa
    for e in b.emprestimos:
        juros = e.saldo * e.taxa_anual(cdi) / 4
        amort = e.amortizacao_do_trimestre()
        res.receitas[e.id] = juros
        e.saldo -= amort
        e.trimestres_restantes -= 1
        b.caixa += juros + amort
        res.amortizacoes += amort
    b.emprestimos = [e for e in b.emprestimos if e.trimestres_restantes > 0 and e.saldo > TOLERANCIA]

    # títulos (LFT rende a Selic; na simulação, Selic = CDI) acumulam no valor
    for ti in b.titulos:
        juros = ti.valor * cdi / 4
        res.receitas[ti.id] = juros
        ti.valor += juros
    vencidos = [ti for ti in b.titulos if ti.vencimento <= t]
    for ti in vencidos:
        b.caixa += ti.valor
        res.vencimentos_titulos += ti.valor
    b.titulos = [ti for ti in b.titulos if ti.vencimento > t]

    # aplicação interbancária: 100% do CDI
    if b.interbancaria > 0:
        juros = b.interbancaria * cdi / 4
        res.receitas["interbancaria"] = juros
        b.interbancaria += juros

    # linha de emergência: juros pagos em caixa
    if b.emergencia > TOLERANCIA:
        juros = b.emergencia * (cdi + SPREAD_EMERGENCIA) / 4
        res.despesas["emergencia"] = juros
        b.caixa -= juros

    # depósitos acumulam juros no saldo
    juros_dep = b.depositos * b.taxa_depositos * cdi / 4
    res.despesas["depositos"] = juros_dep
    b.depositos += juros_dep

    # custos fixos
    res.custos = b.custo_fixo_anual / 4
    b.caixa -= res.custos

    # saques: concorrência pagando mais + choques
    pct = sensibilidade_saque * max(0.0, b.concorrencia - b.taxa_depositos)
    for ch in choques:
        if ch.get("tipo") == "saque":
            pct += float(ch["pct"])
    pct = min(pct, 1.0)
    res.saques_pct = pct
    res.saques = b.depositos * pct
    b.depositos -= res.saques
    b.caixa -= res.saques

    # calotes: perda sai do empréstimo e do patrimônio
    for ch in choques:
        if ch.get("tipo") != "calote":
            continue
        alvo = next((e for e in b.emprestimos if e.id == ch.get("emprestimo")), None)
        if alvo is None:
            pre = [e for e in b.emprestimos if e.indexador == "pre"] or b.emprestimos
            alvo = max(pre, key=lambda e: e.saldo, default=None)
        if alvo is None:
            continue
        perda = min(float(ch["valor"]), alvo.saldo)
        alvo.saldo -= perda
        res.perdas_credito += perda

    # caixa negativo: resgata a interbancária e, se faltar, toma a linha de emergência
    if b.caixa < -TOLERANCIA and b.interbancaria > TOLERANCIA:
        resgate = min(-b.caixa, b.interbancaria)
        b.interbancaria -= resgate
        b.caixa += resgate
        res.alertas.append(f"Faltou caixa: o banco resgatou {resgate:.2f} da aplicação interbancária.")
    if b.caixa < -TOLERANCIA:
        tomado = -b.caixa
        b.emergencia += tomado
        b.caixa = 0.0
        res.emergencia_tomada = tomado
        res.alertas.append(f"Faltou caixa: o banco tomou {tomado:.2f} na linha de emergência (CDI + 4% a.a.).")
    elif b.emergencia > TOLERANCIA:
        sobra = b.caixa - FOLGA_DEVOLUCAO * b.depositos
        if sobra > TOLERANCIA:
            pago = min(sobra, b.emergencia)
            b.emergencia -= pago
            b.caixa -= pago
            res.emergencia_devolvida = pago

    res.margem = sum(res.receitas.values()) - sum(res.despesas.values()) - res.custos
    res.lucro = res.margem + res.resultado_mercado - res.perdas_credito
    b.patrimonio += res.lucro
    b.trimestre = t
    b.cdi = cdi

    diferenca = checar_identidade(b)
    if abs(diferenca) > 1e-6:
        raise AssertionError(f"Balanço não fecha: diferença de {diferenca:.8f}")
    return b, res
