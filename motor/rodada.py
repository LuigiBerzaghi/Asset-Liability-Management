"""Orquestra a partida: reunião em andamento, propostas, votação e fechamento."""
from __future__ import annotations

from .armazenamento import Armazenamento
from .configuracao import Config
from .formato import num
from .modelos import Banco, ResultadoTrimestre
from .simulacao import ErroOperacao, rodar_trimestre

PROPONENTE_PADRAO = "Equipe toda"


def garantir_inicio(cfg: Config, arm: Armazenamento) -> None:
    if arm.ultimo() is None:
        b = cfg.banco_inicial()
        arm.salvar_trimestre(0, {
            "reuniao": 0, "banco": b.to_dict(), "resultado": None, "decisoes": [],
            "eventos": [], "cdi": b.cdi, "nivel": 0,
        })


def reuniao_vazia(n: int) -> dict:
    return {
        "reuniao": n, "etapa": 0, "etapa_inicio": None, "propostas": [],
        "choque_sorteado": None, "checklist": {}, "notas": {}, "presentes": [],
    }


def reuniao_atual(arm: Armazenamento, n: int | None = None) -> dict:
    """Documento da reunião n (cria vazio se não existir). Sem n, usa o trimestre seguinte ao último fechado."""
    if n is None:
        n = arm.ultimo()["trimestre"] + 1
    st = arm.reuniao()
    if not st or st.get("reuniao") != n:
        st = reuniao_vazia(n)
        arm.salvar_reuniao(st)
    return st


def descrever(op: dict) -> str:
    t = op.get("tipo")
    if t == "credito":
        taxa = f"{num(op['taxa'] * 100)}%" if op.get("indexador", "pre") == "pre" else f"CDI + {num(op['taxa'] * 100)}%"
        anos = int(op["trimestres"]) / 4
        prazo = f"{num(anos, 0 if anos.is_integer() else 1)} ano{'s' if anos != 1 else ''}"
        return f"Conceder crédito de R$ {num(op['valor'], 1)} mi a {taxa}, {prazo}"
    if t == "taxa_depositos":
        return f"Pagar {num(op['pct_cdi'] * 100, 0)}% do CDI nos depósitos"
    if t == "aplicar_interbancaria":
        return f"Aplicar R$ {num(op['valor'], 1)} mi na interbancária"
    if t == "resgatar_interbancaria":
        return f"Resgatar R$ {num(op['valor'], 1)} mi da interbancária"
    return f"Operação {t}"


def nova_proposta(st: dict, op: dict, origem: str, proponente: str = PROPONENTE_PADRAO,
                  descricao: str | None = None) -> dict:
    usados = [int(p["id"].split("P")[-1]) for p in st["propostas"]]
    pid = f"R{st['reuniao']}-P{max(usados, default=0) + 1}"
    op = {**op}
    if op.get("tipo") == "credito":
        op["id"] = pid
    p = {
        "id": pid, "descricao": descricao or descrever(op), "op": op, "origem": origem,
        "proponente": proponente, "votos_sim": 0, "votos_nao": 0,
        "justificativa": "", "esperado": "",
    }
    st["propostas"].append(p)
    return p


def aprovada(p: dict) -> bool:
    """Maioria decide; empate = não fazer."""
    return p.get("votos_sim", 0) > p.get("votos_nao", 0)


def _eventos_e_efeitos(cfg: Config, n: int, sorteado: str | None, concorrencia: float):
    r = cfg.reuniao(n)
    dilemas = [cfg.eventos[e] for e in r.get("dilemas", []) if e in cfg.eventos]
    choque_ids = list(r.get("choques", [])) + ([sorteado] if sorteado else [])
    choques = [cfg.eventos[e] for e in choque_ids if e in cfg.eventos]
    choques_motor = []
    for ev in dilemas + choques:
        ef = ev.get("efeito") or {}
        if "concorrencia_pct_cdi" in ef:
            concorrencia = ef["concorrencia_pct_cdi"]
        if "saque_pct" in ef:
            choques_motor.append({"tipo": "saque", "pct": ef["saque_pct"]})
        if "calote" in ef:
            choques_motor.append({"tipo": "calote", "valor": ef["calote"], "emprestimo": ef.get("emprestimo")})
    return dilemas, choque_ids, choques_motor, concorrencia


def _rodar(cfg: Config, arm: Armazenamento, st: dict):
    ult = arm.ultimo()
    banco = Banco.from_dict(ult["banco"])
    n = st["reuniao"]
    r = cfg.reuniao(n)
    if r is None:
        raise ErroOperacao("A temporada acabou: não há reunião no roteiro.")
    aprovadas = [p for p in st["propostas"] if aprovada(p)]
    dilemas, choque_ids, choques, conc = _eventos_e_efeitos(cfg, n, st.get("choque_sorteado"), banco.concorrencia)
    novo, res = rodar_trimestre(
        banco, r["cdi"], [p["op"] for p in aprovadas], choques, concorrencia=conc,
        sensibilidade_saque=cfg.parametros.get("sensibilidade_saque", 0.4),
    )
    return banco, novo, res, r, dilemas, choque_ids


def validar(cfg: Config, arm: Armazenamento, st: dict) -> str | None:
    """Roda o trimestre sem salvar. Devolve a mensagem de erro, se houver."""
    try:
        _rodar(cfg, arm, st)
    except ErroOperacao as e:
        return str(e)
    return None


def aconteceu(p: dict, ok: bool, antes: Banco, res: ResultadoTrimestre) -> str:
    op = p["op"]
    t = op.get("tipo")
    if not ok:
        if t == "taxa_depositos" and res.saques > 0.0005:
            return f"não executada; saíram {num(res.saques)} em saques ({num(res.saques_pct * 100, 1)}% dos depósitos)"
        if t == "credito":
            return "não executada; o caixa continuou parado"
        return "não executada"
    if t == "credito":
        return f"rendeu {num(res.receitas.get(p['id'], 0.0))} de juros no trimestre"
    if t == "taxa_depositos":
        extra = antes.depositos * (op["pct_cdi"] - antes.taxa_depositos) * res.cdi / 4
        palavra = "custo extra" if extra >= 0 else "economia"
        return f"{palavra} de {num(abs(extra))} nos depósitos; saques de {num(res.saques)}"
    if t == "aplicar_interbancaria":
        return f"a aplicação rendeu {num(res.receitas.get('interbancaria', 0.0))}"
    return "executada"


def fechar(cfg: Config, arm: Armazenamento, st: dict) -> dict:
    banco, novo, res, r, dilemas, choque_ids = _rodar(cfg, arm, st)
    n = st["reuniao"]
    decisoes = []
    for p in st["propostas"]:
        ok = aprovada(p)
        decisoes.append({**p, "aprovada": ok, "trimestre": n,
                         "aconteceu": aconteceu(p, ok, banco, res), "avaliacao": None})
    snap = {
        "trimestre": n, "reuniao": n, "banco": novo.to_dict(), "resultado": res.to_dict(), "decisoes": decisoes,
        "dilemas": [e["id"] for e in dilemas], "choques": choque_ids,
        "eventos": [e["id"] for e in dilemas] + choque_ids,
        "cdi": r["cdi"], "cdi_anterior": banco.cdi, "focus": r.get("focus"), "copom": r.get("copom"),
        "nivel": r.get("nivel", 0), "presentes": st.get("presentes", []),
        "aula": r.get("aula"), "data": r.get("data"), "notas": st.get("notas", {}),
    }
    arm.salvar_trimestre(n, snap)
    arm.limpar_reuniao()
    return snap


def historico(arm: Armazenamento) -> list[dict]:
    """Todas as decisões, da mais recente para a mais antiga."""
    out = []
    for s in arm.trimestres():
        out.extend(s.get("decisoes", []))
    return list(reversed(out))
