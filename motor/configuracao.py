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
    conferir(cfg)
    return cfg


def conferir(cfg: Config) -> None:
    """Preenche cfg.erros (impedem jogar) e cfg.avisos (só atenção)."""
    try:
        b = cfg.banco_inicial()
        dif = b.ativo - (b.passivo + b.patrimonio)
        if abs(dif) > 1e-6:
            cfg.erros.append(f"Balanço inicial não fecha: ativo − passivo − PL = {dif:.2f}")
    except Exception as e:  # noqa: BLE001
        cfg.erros.append(f"Balanço inicial inválido: {e}")

    numeros = [r.get("numero") for r in cfg.reunioes]
    if numeros != list(range(1, len(numeros) + 1)):
        cfg.erros.append("As reuniões do roteiro precisam ser numeradas 1, 2, 3...")
    nivel_anterior = 0
    for r in cfg.reunioes:
        n = r.get("numero")
        if r.get("nivel", 0) < nivel_anterior:
            cfg.avisos.append(f"R{n}: o nível volta para trás ({r['nivel']} < {nivel_anterior}).")
        nivel_anterior = r.get("nivel", 0)
        if "cdi" not in r:
            cfg.erros.append(f"R{n}: falta o CDI do trimestre.")
        for eid in r.get("dilemas", []) + r.get("choques", []) + r.get("sorteio", []):
            ev = cfg.eventos.get(eid)
            if ev is None:
                cfg.erros.append(f"R{n}: o evento '{eid}' não existe em eventos.yaml.")
            elif ev.get("nivel", 0) > r.get("nivel", 0):
                cfg.avisos.append(f"R{n}: o evento '{eid}' é do nível {ev['nivel']}, acima do nível da reunião.")

    for eid, ev in cfg.eventos.items():
        if "nivel" not in ev:
            cfg.avisos.append(f"O evento '{eid}' não tem nível definido.")
        prop = ev.get("proposta")
        if prop and prop.get("tipo") not in OPERACOES_SUPORTADAS:
            nivel = NIVEL_OPERACAO.get(prop.get("tipo"), "?")
            cfg.avisos.append(
                f"O evento '{eid}' propõe '{prop.get('tipo')}', que só entra no motor no nível {nivel}."
            )
