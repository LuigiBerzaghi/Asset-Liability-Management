"""Ciclo da temporada: em que reunião estamos e em que fase ela está.

Fases de cada reunião:
    pronta     → preparada; a turma vê só o número e a data
    andamento  → a reunião começou (abertura, aula, comitê)
    fechada    → o trimestre rodou; o resultado está visível

Botão principal do diretor:
    pronta → Começar · andamento → Liberar novidade (só se a reunião abre nível) → comitê
    → Fechar trimestre (no comitê) → fechada → Avançar para a próxima.

As novidades de um nível (operações e telas) só abrem no clique em Liberar novidade,
depois da dor e da pergunta. Avançar prepara a próxima reunião mas não libera nada.
Cada mudança de fase sobe a `versao` do estado: uma aba atrasada é recusada.
"""
from __future__ import annotations

from .armazenamento import Armazenamento, agora
from .configuracao import NIVEL_OPERACAO, Config
from .simulacao import OPERACOES_SUPORTADAS

PRONTA, ANDAMENTO, FECHADA = "pronta", "andamento", "fechada"
NOMES_FASE = {PRONTA: "pronta", ANDAMENTO: "ao vivo", FECHADA: "encerrada"}

NOME_OPERACAO = {
    "credito": "conceder crédito", "taxa_depositos": "mudar a taxa dos depósitos",
    "aplicar_interbancaria": "aplicação interbancária", "resgatar_interbancaria": "resgate da interbancária",
    "comprar_lft": "comprar LFT", "vender_lft": "vender LFT", "captar_cdb_pre": "captar com CDB prefixado",
    "comprar_titulo": "comprar LTN, NTN-F e NTN-B", "vender_titulo": "vender títulos",
    "captar_cdb_ipca": "captar com CDB IPCA+", "di_futuro": "DI futuro",
}


class ErroTemporada(RuntimeError):
    """Ação fora de hora (fase errada, estado mudou em outra aba...)."""


# ---------------------------------------------------------------- leitura
def estado(arm: Armazenamento, cfg: Config | None = None) -> dict:
    """Estado salvo; se não existir (partida antiga), deduz do último trimestre."""
    est = arm.doc("estado")
    if est:
        return est
    ult = arm.ultimo()
    t = ult["trimestre"] if ult else 0
    n = t + 1
    reun = arm.reuniao()
    comecou = bool(reun and reun.get("reuniao") == n and (reun.get("etapa") or reun.get("propostas")))
    est = {"reuniao": n, "fase": ANDAMENTO if comecou else PRONTA, "novidade_liberada": comecou,
           "versao": 0, "atualizado_em": agora(), "inicio_em": None}
    arm.salvar_doc("estado", est)
    return est


def _rot(reunioes: list[dict], n: int) -> dict | None:
    return next((r for r in reunioes if r["numero"] == n), None)


def nivel_anterior(reunioes: list[dict], n: int) -> int:
    return max((r.get("nivel", 0) for r in reunioes if r["numero"] < n), default=0)


def libera(reunioes: list[dict], n: int) -> bool:
    """A reunião n abre um nível novo?"""
    r = _rot(reunioes, n)
    return bool(r) and r.get("nivel", 0) > nivel_anterior(reunioes, n)


def nivel_efetivo(reunioes: list[dict], est: dict) -> int:
    n = est["reuniao"]
    r = _rot(reunioes, n)
    if r is None:
        return max((x.get("nivel", 0) for x in reunioes), default=0)
    if libera(reunioes, n) and est["fase"] != FECHADA and not est.get("novidade_liberada"):
        return nivel_anterior(reunioes, n)
    return r.get("nivel", 0)


def novidade(reunioes: list[dict], n: int) -> dict | None:
    """O que a reunião n libera: níveis novos e operações (nomes) que passam a valer."""
    if not libera(reunioes, n):
        return None
    de, ate = nivel_anterior(reunioes, n), _rot(reunioes, n).get("nivel", 0)
    ops = [k for k, nv in NIVEL_OPERACAO.items() if de < nv <= ate]
    return {
        "de": de, "ate": ate,
        "operacoes": [NOME_OPERACAO.get(k, k) for k in ops if k in OPERACOES_SUPORTADAS],
        "em_construcao": [NOME_OPERACAO.get(k, k) for k in ops if k not in OPERACOES_SUPORTADAS],
    }


def botao_principal(reunioes: list[dict], est: dict) -> tuple[str, str]:
    """(ação, rótulo) do botão grande do Painel do diretor."""
    n, fase = est["reuniao"], est["fase"]
    if _rot(reunioes, n) is None:
        return "nenhum", "Temporada encerrada"
    if fase == PRONTA:
        return "comecar", f"Começar a R{n}"
    if fase == ANDAMENTO:
        if libera(reunioes, n) and not est.get("novidade_liberada"):
            return "liberar", f"Liberar novidade do nível {_rot(reunioes, n)['nivel']}"
        return "comite", f"Continuar a R{n} no comitê"
    if _rot(reunioes, n + 1) is None:
        return "avancar", "Encerrar a temporada"
    return "avancar", f"Avançar para a R{n + 1}"


def previa_avanco(cfg: Config, est: dict) -> dict:
    """O que muda se o diretor avançar agora (para a janela de confirmação)."""
    n = est["reuniao"] + 1
    r = cfg.reuniao(n)
    if r is None:
        return {"numero": n, "fim": True}
    nov = novidade(cfg.reunioes, n)
    choques = list(r.get("choques", [])) + (["(sorteio)"] if r.get("sorteio") else [])
    return {
        "numero": n, "fim": False, "data": r.get("data"), "nivel": r.get("nivel", 0), "aula": r.get("aula", ""),
        "libera": nov, "dilemas": [cfg.eventos[e]["titulo"] for e in r.get("dilemas", []) if e in cfg.eventos],
        "n_choques": len(choques), "abertura": r.get("abertura"),
    }


# ---------------------------------------------------------------- ações
def _conferir_versao(est: dict, versao: int | None) -> None:
    if versao is not None and versao != est.get("versao", 0):
        raise ErroTemporada("O estado mudou em outra aba ou dispositivo. A tela foi recarregada; confira e tente de novo.")


def _salvar(arm: Armazenamento, est: dict) -> dict:
    est = {**est, "versao": est.get("versao", 0) + 1, "atualizado_em": agora()}
    arm.salvar_doc("estado", est)
    return est


def _diario(arm: Armazenamento, n: int, acao: str, detalhe: str = "", motivo: str = "") -> None:
    from . import roteiro  # evita import circular

    roteiro.registrar(arm, n, acao, detalhe=detalhe, motivo=motivo)


def comecar(cfg: Config, arm: Armazenamento, versao: int | None = None) -> dict:
    from . import rodada

    est = estado(arm)
    _conferir_versao(est, versao)
    if est["fase"] != PRONTA:
        raise ErroTemporada("A reunião já começou.")
    if cfg.reuniao(est["reuniao"]) is None:
        raise ErroTemporada("A temporada acabou.")
    rodada.reuniao_atual(arm, est["reuniao"])
    return _salvar(arm, {**est, "fase": ANDAMENTO, "inicio_em": agora()})


def cancelar_inicio(cfg: Config, arm: Armazenamento, versao: int | None = None) -> dict:
    est = estado(arm)
    _conferir_versao(est, versao)
    if est["fase"] != ANDAMENTO:
        raise ErroTemporada("A reunião não está em andamento.")
    return _salvar(arm, {**est, "fase": PRONTA, "novidade_liberada": False, "inicio_em": None})


def liberar(cfg: Config, arm: Armazenamento, versao: int | None = None) -> dict:
    est = estado(arm)
    _conferir_versao(est, versao)
    if est["fase"] != ANDAMENTO:
        raise ErroTemporada("A novidade só é liberada durante a reunião.")
    nov = novidade(cfg.reunioes, est["reuniao"])
    if not nov:
        raise ErroTemporada("Esta reunião não abre nível novo.")
    est = _salvar(arm, {**est, "novidade_liberada": True, "liberada_em": agora()})
    _diario(arm, est["reuniao"], "Novidade liberada", f"nível {nov['ate']}: " + ", ".join(nov["operacoes"] or ["telas novas"]))
    return est


def fechar(cfg: Config, arm: Armazenamento, versao: int | None = None, sem_decisoes: bool = False) -> dict:
    """Roda o trimestre da reunião atual. Devolve o snapshot salvo."""
    from . import rodada

    est = estado(arm)
    _conferir_versao(est, versao)
    if est["fase"] == FECHADA:
        raise ErroTemporada("O trimestre desta reunião já foi fechado.")
    n = est["reuniao"]
    if cfg.reuniao(n) is None:
        raise ErroTemporada("A temporada acabou.")
    st = rodada.reuniao_atual(arm, n)
    if sem_decisoes:
        for p in st["propostas"]:
            p["votos_sim"], p["votos_nao"] = 0, 0
            p["justificativa"] = p.get("justificativa") or "não votada"
    snap = rodada.fechar(cfg, arm, st)
    _salvar(arm, {**est, "fase": FECHADA, "novidade_liberada": libera(cfg.reunioes, n) or est.get("novidade_liberada", False),
                  "fechada_em": agora()})
    if sem_decisoes:
        _diario(arm, n, "Trimestre fechado sem decisões", "o banco seguiu como estava")
    return snap


def avancar(cfg: Config, arm: Armazenamento, versao: int | None = None) -> dict:
    from . import rodada

    est = estado(arm)
    _conferir_versao(est, versao)
    if est["fase"] != FECHADA:
        raise ErroTemporada("Feche o trimestre da reunião atual antes de avançar.")
    n = est["reuniao"]
    arm.salvar_doc("restauro", {"estado": est, "criado_em": agora()})
    novo = _salvar(arm, {"reuniao": n + 1, "fase": PRONTA, "novidade_liberada": False, "inicio_em": None,
                         "versao": est.get("versao", 0)})
    if cfg.reuniao(n + 1) is not None:
        arm.salvar_reuniao(rodada.reuniao_vazia(n + 1))
    else:
        arm.limpar_reuniao()
    _diario(arm, n, "Avançou", f"da R{n} para a R{n + 1}" if cfg.reuniao(n + 1) else "temporada encerrada")
    return novo


def pode_desfazer_avanco(arm: Armazenamento, est: dict) -> bool:
    rest = arm.doc("restauro")
    return bool(est["fase"] == PRONTA and rest and rest["estado"]["reuniao"] == est["reuniao"] - 1)


def desfazer_avanco(cfg: Config, arm: Armazenamento, versao: int | None = None) -> dict:
    est = estado(arm)
    _conferir_versao(est, versao)
    if not pode_desfazer_avanco(arm, est):
        raise ErroTemporada("Só dá para desfazer o avanço antes de a próxima reunião começar.")
    anterior = arm.doc("restauro")["estado"]
    arm.limpar_reuniao()
    arm.apagar_doc("restauro")
    novo = _salvar(arm, {**anterior, "versao": est.get("versao", 0)})
    _diario(arm, anterior["reuniao"], "Avanço desfeito", f"voltou para a R{anterior['reuniao']} encerrada")
    return novo


def reabrir(cfg: Config, arm: Armazenamento, versao: int | None = None) -> dict:
    """Desfaz o fechamento do trimestre da reunião atual e devolve as propostas à mesa."""
    est = estado(arm)
    _conferir_versao(est, versao)
    if est["fase"] != FECHADA:
        raise ErroTemporada("Só dá para reabrir uma reunião encerrada.")
    n = est["reuniao"]
    snap = arm.trimestre(n)
    if snap is None or n == 0:
        raise ErroTemporada("Não há trimestre fechado para desfazer.")
    campos = ("id", "descricao", "op", "origem", "proponente", "votos_sim", "votos_nao", "justificativa", "esperado")
    propostas = [{k: d.get(k) for k in campos} for d in snap.get("decisoes", [])]
    arm.apagar_trimestre(n)
    arm.salvar_reuniao({"reuniao": n, "etapa": 99, "etapa_inicio": None, "propostas": propostas,
                        "choque_sorteado": next((c for c in snap.get("choques", []) if c not in (cfg.reuniao(n) or {}).get("choques", [])), None),
                        "checklist": {}, "notas": {}, "presentes": snap.get("presentes", [])})
    novo = _salvar(arm, {**est, "fase": ANDAMENTO})
    _diario(arm, n, "Trimestre reaberto", f"o fechamento do T{n} foi desfeito; propostas e votos voltaram à mesa")
    return novo


def reiniciar(arm: Armazenamento, manter_roteiro: bool = True) -> None:
    arm.reiniciar(manter=("roteiro_", "diario") if manter_roteiro else ())
    if manter_roteiro:
        _diario(arm, 1, "Temporada reiniciada", "o banco voltou à abertura; o roteiro editado foi mantido")
