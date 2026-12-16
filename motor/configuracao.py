"""Leitura e conferência dos arquivos de configuração (roteiro, eventos, balanço)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .modelos import Banco
from .simulacao import OPERACOES_SUPORTADAS

PASTA_PADRAO = Path(__file__).resolve().parent.parent / "config"

# nível em que cada operação passa a existir no motor
NIVEL_OPERACAO = {
    "credito": 0, "taxa_depositos": 0,
    "aplicar_interbancaria": 1, "resgatar_interbancaria": 1,
    "comprar_lft": 1, "vender_lft": 1, "captar_cdb_pre": 2,
    "comprar_titulo": 3, "vender_titulo": 3, "captar_cdb_ipca": 3, "di_futuro": 4,
}


@dataclass
class Config:
    balanco: dict
    parametros: dict
    reunioes: list[dict]
    eventos: dict[str, dict]
    avisos: list[str] = field(default_factory=list)
    erros: list[str] = field(default_factory=list)
    eventos_base: dict[str, dict] = field(default_factory=dict)  # só os de eventos.yaml
    versao_roteiro: int = 0  # 0 = roteiro.yaml; 1, 2, ... = versões editadas no app

    def reuniao(self, n: int) -> dict | None:
        return next((r for r in self.reunioes if r["numero"] == n), None)

    def banco_inicial(self) -> Banco:
        return Banco.from_dict({"trimestre": 0, **self.balanco})


def carregar(pasta: Path | str = PASTA_PADRAO) -> Config:
    pasta = Path(pasta)
    bal = yaml.safe_load((pasta / "balanco_inicial.yaml").read_text(encoding="utf-8"))
    rot = yaml.safe_load((pasta / "roteiro.yaml").read_text(encoding="utf-8"))
    evs = yaml.safe_load((pasta / "eventos.yaml").read_text(encoding="utf-8"))
    parametros = bal.pop("parametros", {})
    cfg = Config(
        balanco=bal,
        parametros=parametros,
        reunioes=rot.get("reunioes", []),
        eventos={e["id"]: e for e in evs.get("eventos", [])},
    )
    cfg.eventos_base = dict(cfg.eventos)
    conferir(cfg)
    return cfg


def conferir(cfg: Config) -> None:
    """Preenche cfg.erros (impedem jogar) e cfg.avisos (só atenção)."""
    cfg.erros, cfg.avisos = [], []
    try:
        b = cfg.banco_inicial()
        dif = b.ativo - (b.passivo + b.patrimonio)
        if abs(dif) > 1e-6:
            cfg.erros.append(f"Balanço inicial não fecha: ativo − passivo − PL = {dif:.2f}")
    except Exception as e:  # noqa: BLE001
        cfg.erros.append(f"Balanço inicial inválido: {e}")
    erros, avisos = conferir_reunioes(cfg.reunioes, cfg.eventos)
    cfg.erros += erros
    cfg.avisos += avisos


def conferir_reunioes(reunioes: list[dict], eventos: dict[str, dict]) -> tuple[list[str], list[str]]:
    """Confere um roteiro (do arquivo ou editado no app). Devolve (erros, avisos)."""
    erros, avisos = [], []
    numeros = [r.get("numero") for r in reunioes]
    if numeros != list(range(1, len(numeros) + 1)):
        erros.append("As reuniões do roteiro precisam ser numeradas 1, 2, 3...")
    if not reunioes:
        erros.append("O roteiro não tem nenhuma reunião.")
    nivel_anterior = 0
    for r in reunioes:
        n = r.get("numero")
        nivel = r.get("nivel", 0)
        if nivel < nivel_anterior:
            avisos.append(f"R{n}: o nível volta para trás ({nivel} < {nivel_anterior}).")
        elif nivel > nivel_anterior + 1:
            avisos.append(f"R{n}: pula do nível {nivel_anterior} para o {nivel}; a turma recebe dois níveis de uma vez.")
        nivel_anterior = max(nivel_anterior, nivel)
        if not str(r.get("aula") or "").strip():
            erros.append(f"R{n}: falta a aula.")
        cdi = r.get("cdi")
        if cdi is None:
            erros.append(f"R{n}: falta o CDI do trimestre.")
        elif not 0 < float(cdi) < 1:
            erros.append(f"R{n}: CDI de {cdi} fora do razoável (use fração, ex.: 0.145 para 14,5%).")
        for eid in r.get("dilemas", []) + r.get("choques", []) + r.get("sorteio", []):
            ev = eventos.get(eid)
            if ev is None:
                erros.append(f"R{n}: o evento '{eid}' não existe.")
                continue
            if ev.get("nivel", 0) > nivel:
                avisos.append(f"R{n}: o evento '{ev.get('titulo', eid)}' é do nível {ev['nivel']}, acima do nível da reunião.")
            prop = ev.get("proposta") or {}
            nv_op = NIVEL_OPERACAO.get(prop.get("tipo"), 0)
            if prop and nv_op > nivel:
                avisos.append(f"R{n}: '{ev.get('titulo', eid)}' propõe uma operação do nível {nv_op}, que a turma ainda não tem.")

    usados = {e for r in reunioes for e in r.get("dilemas", []) + r.get("choques", []) + r.get("sorteio", [])}
    for eid, ev in eventos.items():
        if eid not in usados:
            continue
        if "nivel" not in ev:
            avisos.append(f"O evento '{eid}' não tem nível definido.")
        prop = ev.get("proposta")
        if prop and prop.get("tipo") not in OPERACOES_SUPORTADAS:
            nivel = NIVEL_OPERACAO.get(prop.get("tipo"), "?")
            avisos.append(
                f"O evento '{ev.get('titulo', eid)}' propõe '{prop.get('tipo')}', que só entra no motor no nível {nivel}."
            )
    return erros, avisos
