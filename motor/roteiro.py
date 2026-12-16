"""Roteiro editável no app: versões, edição das reuniões futuras, ajustes e diário do diretor.

O roteiro.yaml é a versão 0 e nunca é alterado pelo app. Cada edição feita no app
gera uma versão nova (roteiro_v001, roteiro_v002, ...) com data e motivo; a versão
ativa é a que vale para o jogo. Reuniões que já aconteceram ficam travadas.
"""
from __future__ import annotations

import copy

from .armazenamento import Armazenamento, agora
from .configuracao import Config, carregar, conferir, conferir_reunioes
from .formato import num

CAMPOS_EDITAVEIS = ("data", "nivel", "aula", "abertura", "pergunta", "material", "cdi", "copom", "focus",
                    "dilemas", "choques", "sorteio", "dor")
LIMITE_DIARIO = 500


class ErroRoteiro(ValueError):
    """Edição recusada (mexe no passado, roteiro inválido...). `erros` traz a lista."""

    def __init__(self, msg: str, erros: list[str] | None = None):
        super().__init__(msg)
        self.erros = erros or [msg]


# ---------------------------------------------------------------- diário
def registrar(arm: Armazenamento, reuniao: int, acao: str, detalhe: str = "", motivo: str = "") -> None:
    d = arm.doc("diario", {"entradas": []})
    d["entradas"].append({"em": agora(), "reuniao": reuniao, "acao": acao, "detalhe": detalhe, "motivo": motivo})
    d["entradas"] = d["entradas"][-LIMITE_DIARIO:]
    arm.salvar_doc("diario", d)


def diario(arm: Armazenamento) -> list[dict]:
    """Entradas do diário, da mais recente para a mais antiga."""
    return list(reversed(arm.doc("diario", {"entradas": []})["entradas"]))


# ---------------------------------------------------------------- versões
def _nome(k: int) -> str:
    return f"roteiro_v{k:03d}"


def versao_ativa(arm: Armazenamento) -> dict | None:
    at = arm.doc("roteiro_ativo")
    return arm.doc(_nome(at["versao"])) if at and at.get("versao") else None


def aplicar(cfg: Config, arm: Armazenamento) -> Config:
    """Troca o roteiro do arquivo pela versão ativa editada no app (se houver)."""
    v = versao_ativa(arm)
    if v:
        cfg.reunioes = copy.deepcopy(v["reunioes"])
        cfg.eventos = {**cfg.eventos_base, **copy.deepcopy(v.get("eventos_extra", {}))}
        cfg.versao_roteiro = v["versao"]
        conferir(cfg)
    return cfg


def eventos_extra(cfg: Config) -> dict:
    return {k: v for k, v in cfg.eventos.items() if k not in cfg.eventos_base}


def versoes(arm: Armazenamento) -> list[dict]:
    """Resumo das versões salvas, da mais recente para a mais antiga."""
    out = []
    for nome in reversed(arm.listar("roteiro_v")):
        v = arm.doc(nome)
        out.append({k: v.get(k) for k in ("versao", "criado_em", "motivo", "acao", "reuniao_atual", "mudancas")}
                   | {"n_reunioes": len(v["reunioes"])})
    return out


def primeira_editavel(est: dict) -> int:
    """Primeira reunião que ainda pode mudar."""
    return est["reuniao"] + (1 if est["fase"] == "fechada" else 0)


def primeira_estrutural(est: dict) -> int:
    """Primeira reunião que pode ser removida, juntada ou movida (a reunião ao vivo não pode)."""
    return est["reuniao"] + (0 if est["fase"] == "pronta" else 1)


def _mudancas(antes: list[dict], depois: list[dict]) -> list[str]:
    """Descrição curta do que mudou, para o histórico de versões."""
    a = {r["numero"]: r for r in antes}
    d = {r["numero"]: r for r in depois}
    out = []
    if len(antes) != len(depois):
        out.append(f"temporada com {len(depois)} reuniões (antes {len(antes)})")
    nomes = {"data": "data", "nivel": "nível", "aula": "aula", "abertura": "abertura", "pergunta": "pergunta",
             "material": "material", "cdi": "CDI", "copom": "Copom", "focus": "Focus", "dilemas": "eventos de decisão",
             "choques": "choques", "sorteio": "sorteio", "dor": "dor"}
    for n in sorted(set(a) & set(d)):
        for campo in CAMPOS_EDITAVEIS:
            va, vd = a[n].get(campo), d[n].get(campo)
            if va == vd or (not va and not vd):
                continue
            if campo == "cdi" and va is not None and vd is not None:
                out.append(f"R{n}: CDI {num(va * 100)}% → {num(vd * 100)}%")
            else:
                out.append(f"R{n}: {nomes[campo]}")
    return out[:30]


def salvar_versao(cfg: Config, arm: Armazenamento, est: dict, reunioes: list[dict], extras: dict | None = None,
                  motivo: str = "", acao: str = "Roteiro editado") -> tuple[int, list[str]]:
    """Valida e grava uma versão nova do roteiro. Devolve (número da versão, avisos)."""
    reunioes = renumerar(copy.deepcopy(reunioes))
    extras = copy.deepcopy(eventos_extra(cfg) if extras is None else extras)
    limite = primeira_editavel(est)
    atuais = {r["numero"]: r for r in cfg.reunioes}
    novas = {r["numero"]: r for r in reunioes}
    for n in range(1, limite):
        if n in atuais and _sem_campos_vazios(atuais[n]) != _sem_campos_vazios(novas.get(n, {})):
            raise ErroRoteiro(f"A R{n} já aconteceu e não pode mudar.")
    if len(reunioes) < limite - 1:
        raise ErroRoteiro("A edição apagaria reuniões que já aconteceram.")
    erros, avisos = conferir_reunioes(reunioes, {**cfg.eventos_base, **extras})
    if erros:
        raise ErroRoteiro("O roteiro editado tem erros e não foi salvo.", erros)
    mudancas = _mudancas(cfg.reunioes, reunioes)
    if not mudancas and extras == eventos_extra(cfg):
        raise ErroRoteiro("Nada mudou no roteiro.")
    k = max((int(nm[len("roteiro_v"):]) for nm in arm.listar("roteiro_v")), default=0) + 1
    arm.salvar_doc(_nome(k), {"versao": k, "criado_em": agora(), "motivo": motivo, "acao": acao,
                              "reuniao_atual": est["reuniao"], "fase": est["fase"], "mudancas": mudancas,
                              "reunioes": reunioes, "eventos_extra": extras})
    arm.salvar_doc("roteiro_ativo", {"versao": k})
    registrar(arm, est["reuniao"], acao, detalhe=f"versão {k} do roteiro · " + ("; ".join(mudancas[:6]) or "eventos"),
              motivo=motivo)
    cfg.reunioes, cfg.eventos, cfg.versao_roteiro = reunioes, {**cfg.eventos_base, **extras}, k
    conferir(cfg)
    return k, avisos


def _sem_campos_vazios(r: dict) -> dict:
    return {k: v for k, v in r.items() if v not in (None, "", [], {})}


def restaurar(cfg: Config, arm: Armazenamento, est: dict, versao: int, motivo: str = "") -> tuple[int, list[str]]:
    """Volta o futuro para o de uma versão anterior (0 = roteiro.yaml). O passado continua como está."""
    if versao == 0:
        origem, extras = carregar().reunioes, {}
    else:
        v = arm.doc(_nome(versao))
        if not v:
            raise ErroRoteiro(f"A versão {versao} não existe.")
        origem, extras = v["reunioes"], v.get("eventos_extra", {})
    limite = primeira_editavel(est)
    passado = [r for r in cfg.reunioes if r["numero"] < limite]
    futuro = [r for r in origem if r["numero"] >= limite]
    # eventos extras usados no passado continuam existindo
    usados = {e for r in passado for e in r.get("dilemas", []) + r.get("choques", [])}
    extras = {**{k: v for k, v in eventos_extra(cfg).items() if k in usados}, **extras}
    nome = "roteiro original (arquivo)" if versao == 0 else f"versão {versao}"
    return salvar_versao(cfg, arm, est, passado + copy.deepcopy(futuro), extras, motivo=motivo,
                         acao=f"Roteiro restaurado para a {nome}")


# ---------------------------------------------------------------- edição (funções puras)
def renumerar(reunioes: list[dict]) -> list[dict]:
    for i, r in enumerate(reunioes, start=1):
        r["numero"] = i
    return reunioes


def _idx(reunioes: list[dict], n: int) -> int:
    for i, r in enumerate(reunioes):
        if r["numero"] == n:
            return i
    raise ErroRoteiro(f"A R{n} não existe.")


def _exigir(n: int, limite: int, verbo: str = "") -> None:
    if n < limite:
        raise ErroRoteiro(f"A R{n} já aconteceu ou está acontecendo; só as reuniões a partir da R{limite} podem mudar.")


def editar(reunioes: list[dict], n: int, limite: int, **campos) -> list[dict]:
    _exigir(n, limite, "editar")
    out = copy.deepcopy(reunioes)
    r = out[_idx(out, n)]
    for k, v in campos.items():
        if k not in CAMPOS_EDITAVEIS:
            raise ErroRoteiro(f"O campo '{k}' não é editável.")
        if v in (None, "") and k not in ("cdi", "aula", "nivel"):
            r.pop(k, None)
        else:
            r[k] = v
    return out


def inserir_apos(reunioes: list[dict], n: int, limite: int) -> list[dict]:
    """Nova reunião logo depois da Rn, com a macro e o nível da Rn e sem eventos."""
    _exigir(n + 1, limite, "inserir antes d")
    out = copy.deepcopy(reunioes)
    i = _idx(out, n) if n >= 1 else -1
    base = out[i] if i >= 0 else out[0]
    nova = {"numero": 0, "nivel": base.get("nivel", 0), "aula": "Reunião extra · definir a aula",
            "cdi": base.get("cdi", 0.14), "copom": base.get("copom", ""), "focus": copy.deepcopy(base.get("focus")),
            "dilemas": [], "choques": []}
    out.insert(i + 1, nova)
    return renumerar(out)


def remover(reunioes: list[dict], n: int, limite: int) -> list[dict]:
    _exigir(n, limite, "remover")
    out = copy.deepcopy(reunioes)
    if len(out) <= 1:
        raise ErroRoteiro("A temporada precisa de pelo menos uma reunião.")
    out.pop(_idx(out, n))
    return renumerar(out)


def juntar(reunioes: list[dict], n: int, limite: int) -> list[dict]:
    """Junta a Rn e a Rn+1 numa reunião só: as duas aulas, os eventos das duas, a macro da segunda."""
    _exigir(n, limite, "juntar")
    out = copy.deepcopy(reunioes)
    i = _idx(out, n)
    if i + 1 >= len(out):
        raise ErroRoteiro(f"A R{n} é a última; não há com quem juntar.")
    a, b = out[i], out[i + 1]
    junta = {**a, "nivel": max(a.get("nivel", 0), b.get("nivel", 0)),
             "aula": f"{a.get('aula', '')} + {b.get('aula', '')}".strip(" +"),
             "cdi": b.get("cdi"), "copom": b.get("copom"), "focus": a.get("focus") or b.get("focus"),
             "dilemas": list(dict.fromkeys(a.get("dilemas", []) + b.get("dilemas", []))),
             "choques": list(dict.fromkeys(a.get("choques", []) + b.get("choques", []))),
             "sorteio": list(dict.fromkeys(a.get("sorteio", []) + b.get("sorteio", [])))}
    if not junta["sorteio"]:
        junta.pop("sorteio")
    if a.get("dor") or b.get("dor"):
        junta["dor"] = True
    out[i:i + 2] = [junta]
    return renumerar(out)


def mover(reunioes: list[dict], n: int, delta: int, limite: int) -> list[dict]:
    """Troca a Rn de lugar com a vizinha (delta = -1 sobe, +1 desce)."""
    _exigir(min(n, n + delta), limite, "mover")
    out = copy.deepcopy(reunioes)
    i = _idx(out, n)
    j = i + delta
    if not 0 <= j < len(out):
        raise ErroRoteiro("Não há reunião para trocar de lugar.")
    out[i], out[j] = out[j], out[i]
    return renumerar(out)


def caminho_cdi(reunioes: list[dict], limite: int, cdis: dict[int, float]) -> list[dict]:
    """Muda o CDI de várias reuniões de uma vez (o rumo dos juros)."""
    out = copy.deepcopy(reunioes)
    for n, cdi in cdis.items():
        _exigir(n, limite, "mudar o CDI d")
        out[_idx(out, n)]["cdi"] = float(cdi)
    return out


# ---------------------------------------------------------------- ajustes da reunião
def trocar_evento(reunioes: list[dict], n: int, limite: int, antigo: str, novo: str) -> list[dict]:
    _exigir(n, limite, "mexer n")
    out = copy.deepcopy(reunioes)
    r = out[_idx(out, n)]
    for lista in ("dilemas", "choques", "sorteio"):
        if antigo in r.get(lista, []):
            r[lista] = [novo if e == antigo else e for e in r[lista]]
            return out
    raise ErroRoteiro(f"O evento '{antigo}' não está na R{n}.")


def adiar_evento(reunioes: list[dict], n: int, limite: int, evento: str) -> list[dict]:
    """Tira o evento da Rn e coloca na Rn+1 (mesma lista)."""
    _exigir(n, limite, "mexer n")
    out = copy.deepcopy(reunioes)
    i = _idx(out, n)
    if i + 1 >= len(out):
        raise ErroRoteiro(f"A R{n} é a última; não há para onde adiar.")
    for lista in ("dilemas", "choques"):
        if evento in out[i].get(lista, []):
            out[i][lista] = [e for e in out[i][lista] if e != evento]
            out[i + 1].setdefault(lista, [])
            if evento not in out[i + 1][lista]:
                out[i + 1][lista].append(evento)
            return out
    raise ErroRoteiro(f"O evento '{evento}' não está na R{n}.")


def tirar_evento(reunioes: list[dict], n: int, limite: int, evento: str) -> list[dict]:
    _exigir(n, limite, "mexer n")
    out = copy.deepcopy(reunioes)
    r = out[_idx(out, n)]
    for lista in ("dilemas", "choques", "sorteio"):
        if evento in r.get(lista, []):
            r[lista] = [e for e in r[lista] if e != evento]
            return out
    raise ErroRoteiro(f"O evento '{evento}' não está na R{n}.")


def novo_evento_extra(cfg: Config, n: int, tipo: str, titulo: str, texto: str, efeito: str, valor: float,
                      taxa: float | None = None, prazo_tri: int | None = None, origem: str = "Notícia de mercado") -> dict:
    """Monta um evento escrito na hora pelo diretor. `efeito`: saque | calote | credito | concorrencia | nenhum."""
    if not titulo.strip():
        raise ErroRoteiro("Dê um título ao evento.")
    k = 1 + sum(1 for e in cfg.eventos if e.startswith(f"extra-r{n}-"))
    ev = {"id": f"extra-r{n}-{k}", "nivel": (cfg.reuniao(n) or {}).get("nivel", 0), "tipo": tipo,
          "origem": origem, "titulo": titulo.strip(), "texto": texto.strip(), "extra": True}
    if efeito == "saque":
        if not 0 < valor <= 50:
            raise ErroRoteiro("O saque deve ficar entre 0% e 50% dos depósitos.")
        ev["efeito"] = {"saque_pct": valor / 100}
    elif efeito == "calote":
        if valor <= 0:
            raise ErroRoteiro("O calote precisa ser positivo.")
        ev["efeito"] = {"calote": valor}
    elif efeito == "concorrencia":
        if not 50 <= valor <= 150:
            raise ErroRoteiro("A concorrência deve pagar entre 50% e 150% do CDI.")
        ev["efeito"] = {"concorrencia_pct_cdi": valor / 100}
        ev["proposta"] = {"tipo": "taxa_depositos", "pct_cdi": valor / 100}
    elif efeito == "credito":
        if valor <= 0 or not taxa or not prazo_tri:
            raise ErroRoteiro("O pedido de crédito precisa de valor, taxa e prazo.")
        ev["proposta"] = {"tipo": "credito", "nome": f"Cliente · R{n}", "valor": valor, "indexador": "pre",
                          "taxa": taxa / 100, "trimestres": int(prazo_tri)}
        ev["tipo"] = "dilema"
    elif efeito != "nenhum":
        raise ErroRoteiro(f"Efeito '{efeito}' desconhecido.")
    return ev


def incluir_evento(reunioes: list[dict], n: int, limite: int, ev: dict) -> list[dict]:
    _exigir(n, limite, "mexer n")
    out = copy.deepcopy(reunioes)
    r = out[_idx(out, n)]
    lista = "dilemas" if ev["tipo"] in ("dilema", "oportunidade") else "choques"
    r.setdefault(lista, [])
    r[lista].append(ev["id"])
    return out
