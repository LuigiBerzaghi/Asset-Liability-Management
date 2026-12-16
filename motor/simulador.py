"""Simular a temporada (ou o que falta dela) com perfis de turma, sem salvar nada.

Serve para conferir o roteiro antes e durante o semestre: a crise dói sem quebrar
o banco? a dor de cada reunião aparece? Parte sempre do banco como está hoje.

Perfis (comportamentos típicos, não previsões):
- parada:    não decide nada; o caixa devolvido pelos empréstimos fica parado
- cautelosa: aceita os pedidos que cabem no caixa, mantém caixa de 10% dos depósitos
             e, a partir do nível 1, aplica o resto na interbancária
- arriscada: aceita todos os pedidos de crédito, ignora a concorrência e empresta
             todo o caixa acima de 3% dos depósitos em crédito prefixado de 3 anos
"""
from __future__ import annotations

from . import metricas
from .configuracao import Config
from .modelos import Banco
from .rodada import _eventos_e_efeitos
from .simulacao import OPERACOES_SUPORTADAS, ErroOperacao, aplicar_operacao, rodar_trimestre

PERFIS = {
    "parada": "Turma parada",
    "cautelosa": "Turma cautelosa",
    "arriscada": "Turma arriscada",
}


def _cabe(banco: Banco, ops: list[dict], op: dict, t: int) -> bool:
    b = banco.copia()
    try:
        for o in ops + [op]:
            aplicar_operacao(b, o, t)
    except ErroOperacao:
        return False
    return True


def _caixa_depois(banco: Banco, ops: list[dict], t: int) -> Banco:
    b = banco.copia()
    for o in ops:
        aplicar_operacao(b, o, t)
    return b


def decisoes(perfil: str, banco: Banco, cfg: Config, n: int) -> list[dict]:
    r = cfg.reuniao(n)
    nivel = r.get("nivel", 0)
    t = banco.trimestre + 1
    ops: list[dict] = []
    if perfil == "parada":
        return ops
    for eid in r.get("dilemas", []):
        prop = (cfg.eventos.get(eid) or {}).get("proposta")
        if not prop or prop.get("tipo") not in OPERACOES_SUPORTADAS:
            continue
        if perfil == "arriscada" and prop["tipo"] == "taxa_depositos":
            continue
        if _cabe(banco, ops, prop, t):
            ops.append({**prop, "id": f"sim-{n}-{eid}"} if prop["tipo"] == "credito" else dict(prop))
    b = _caixa_depois(banco, ops, t)
    if perfil == "cautelosa":
        sobra = b.caixa - 0.10 * b.depositos
        if nivel >= 1 and sobra > 0.5:
            ops.append({"tipo": "aplicar_interbancaria", "valor": round(sobra, 4)})
    elif perfil == "arriscada":
        sobra = b.caixa - 0.03 * b.depositos
        if sobra > 0.5:
            ops.append({"tipo": "credito", "id": f"sim-{n}-livre", "nome": "Crédito novo", "valor": round(sobra, 4),
                        "indexador": "pre", "taxa": b.cdi + 0.03, "trimestres": 12})
    return ops


def simular(cfg: Config, banco: Banco, de_n: int, perfil: str) -> list[dict]:
    """Roda as reuniões de `de_n` até o fim do roteiro. Uma linha por reunião."""
    linhas = []
    b = banco.copia()
    sens = cfg.parametros.get("sensibilidade_saque", 0.4)
    for r in [x for x in cfg.reunioes if x["numero"] >= de_n]:
        n = r["numero"]
        sorteado = (r.get("sorteio") or [None])[0]
        _, _, choques, conc = _eventos_e_efeitos(cfg, n, sorteado, b.concorrencia)
        ops = decisoes(perfil, b, cfg, n)
        margem_antes = metricas.margem_prevista(b)["margem"]
        try:
            b, res = rodar_trimestre(b, r["cdi"], ops, choques, concorrencia=conc, sensibilidade_saque=sens)
        except ErroOperacao as e:
            linhas.append({"n": n, "erro": str(e)})
            break
        linhas.append({
            "n": n, "cdi": r["cdi"], "margem": res.margem, "margem_antes": margem_antes, "lucro": res.lucro,
            "pl": b.patrimonio, "liquidez": metricas.liquidez_imediata(b), "emergencia": b.emergencia,
            "emergencia_tomada": res.emergencia_tomada, "saques_pct": res.saques_pct, "dor": bool(r.get("dor")),
        })
    return linhas


def diagnostico(cfg: Config, banco: Banco, de_n: int) -> dict:
    """Os três perfis + alertas em português para o diretor."""
    perfis = {p: simular(cfg, banco, de_n, p) for p in PERFIS}
    alertas = []
    for p, linhas in perfis.items():
        nome = PERFIS[p].lower()
        for l in linhas:
            if "erro" in l:
                alertas.append(f"{PERFIS[p]}: a simulação parou na R{l['n']} ({l['erro']}).")
                break
            if l["pl"] <= 0:
                alertas.append(f"{PERFIS[p]}: o patrimônio fica negativo na R{l['n']}; o banco quebraria.")
                break
            if l["emergencia_tomada"] > 1e-6:
                alertas.append(f"Com uma {nome}, falta caixa na R{l['n']} e o banco usa a linha de emergência "
                               f"({l['emergencia_tomada']:.2f}).")
                break
    for l in perfis["parada"]:
        if l.get("dor") and "margem" in l and l["margem"] >= l["margem_antes"] - 1e-6:
            alertas.append(f"R{l['n']}: a dor não aparece; com a turma parada, a margem não cai nesse trimestre.")
    return {"perfis": perfis, "alertas": alertas, "de": de_n}
