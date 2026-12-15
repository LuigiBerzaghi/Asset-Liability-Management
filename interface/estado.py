"""Contexto de cada execução: configuração, banco atual, reunião, nível e modo de acesso."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from motor import configuracao, rodada
from motor.armazenamento import Armazenamento
from motor.configuracao import Config
from motor.modelos import Banco

PASTA_DADOS = Path(os.environ.get("ALM_DADOS", Path(__file__).resolve().parent.parent / "dados"))
SENHA_PADRAO = "diretor"


@dataclass
class Ctx:
    cfg: Config
    arm: Armazenamento
    snaps: list[dict]
    banco: Banco
    trimestre: int  # último fechado
    n: int  # reunião atual (trimestre + 1)
    rot: dict | None  # roteiro da reunião atual
    nivel: int
    reuniao: dict | None
    modo: str | None
    diretor: bool  # diretor e não está vendo como observador

    @property
    def encerrada(self) -> bool:
        return self.rot is None

    @property
    def ultimo(self) -> dict:
        return self.snaps[-1]

    def salvar_reuniao(self) -> None:
        if self.reuniao is not None:
            self.arm.salvar_reuniao(self.reuniao)


def senha_diretor() -> tuple[str, bool]:
    """Devolve (senha, é_padrão)."""
    try:
        s = st.secrets.get("senha_diretor")
    except Exception:  # noqa: BLE001  (sem secrets.toml)
        s = None
    s = s or os.environ.get("ALM_SENHA_DIRETOR")
    return (s, False) if s else (SENHA_PADRAO, True)


def ctx() -> Ctx:
    cfg = configuracao.carregar()
    arm = Armazenamento(PASTA_DADOS)
    rodada.garantir_inicio(cfg, arm)
    snaps = arm.trimestres()
    ult = snaps[-1]
    t = ult["trimestre"]
    n = t + 1
    rot = cfg.reuniao(n)
    nivel = rot["nivel"] if rot else (cfg.reunioes[-1]["nivel"] if cfg.reunioes else 0)
    reuniao = rodada.reuniao_atual(arm) if rot else None
    modo = st.session_state.get("modo")
    diretor = modo == "diretor" and not st.session_state.get("ver_como_observador", False)
    return Ctx(cfg, arm, snaps, Banco.from_dict(ult["banco"]), t, n, rot, nivel, reuniao, modo, diretor)


def ano_tri(n: int) -> str:
    return f"Ano {(n - 1) // 4 + 1}, {(n - 1) % 4 + 1}º tri"
