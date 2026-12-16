"""Contexto de cada execução: configuração, banco atual, reunião, fase, nível e modo de acesso."""
from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from motor import configuracao, rodada, roteiro, temporada
from motor.armazenamento import Armazenamento, BackendSupabase, copia_local
from motor.configuracao import Config
from motor.modelos import Banco

PASTA_DADOS = Path(os.environ.get("ALM_DADOS", Path(__file__).resolve().parent.parent / "dados"))
PASTA_ENSAIO = Path(tempfile.gettempdir()) / "alm-ensaio"
SENHA_PADRAO = "diretor"


@dataclass
class Ctx:
    cfg: Config
    arm: Armazenamento
    est: dict  # estado da temporada (reunião, fase, versão)
    snaps: list[dict]
    banco: Banco
    trimestre: int  # último trimestre fechado
    n: int  # reunião atual
    rot: dict | None  # roteiro da reunião atual
    nivel: int  # nível efetivo (o que a turma já tem)
    reuniao: dict | None  # documento da reunião (None se encerrada)
    modo: str | None
    diretor: bool  # diretor e não está vendo como observador
    ensaio: bool = False

    @property
    def fase(self) -> str:
        return self.est["fase"]

    @property
    def versao(self) -> int:
        return self.est.get("versao", 0)

    @property
    def encerrada(self) -> bool:
        """A temporada acabou (não há mais reunião no roteiro)."""
        return self.rot is None

    @property
    def ao_vivo(self) -> bool:
        return self.fase == temporada.ANDAMENTO and not self.encerrada

    @property
    def ultimo(self) -> dict:
        return self.snaps[-1]

    @property
    def online(self) -> bool:
        return self.arm.tipo == "supabase"

    def salvar_reuniao(self) -> None:
        if self.reuniao is not None:
            self.arm.salvar_reuniao(self.reuniao)


def segredo(chave: str) -> str | None:
    try:
        v = st.secrets.get(chave)
    except Exception:  # noqa: BLE001  (sem secrets.toml)
        v = None
    return v or os.environ.get(f"ALM_{chave.upper()}")


def senha_diretor() -> tuple[str, bool]:
    """Devolve (senha, é_padrão)."""
    s = segredo("senha_diretor")
    return (s, False) if s else (SENHA_PADRAO, True)


def armazenamento_real() -> Armazenamento:
    """Supabase se houver `supabase_url` e `supabase_key` nos secrets; senão, arquivos locais."""
    partida = segredo("partida") or "temporada-1"
    url, chave = segredo("supabase_url"), segredo("supabase_key")
    if url and chave:
        return Armazenamento(backend=BackendSupabase(url, chave, partida))
    return Armazenamento(PASTA_DADOS, partida)


# ---------------------------------------------------------------- modo ensaio
def entrar_ensaio() -> None:
    nome = f"ensaio-{uuid.uuid4().hex[:8]}"
    copia_local(armazenamento_real(), PASTA_ENSAIO, nome)
    st.session_state["ensaio"] = nome


def sair_ensaio() -> None:
    nome = st.session_state.pop("ensaio", None)
    if nome:
        shutil.rmtree(PASTA_ENSAIO / nome, ignore_errors=True)


def _armazenamento() -> tuple[Armazenamento, bool]:
    nome = st.session_state.get("ensaio")
    if nome and st.session_state.get("modo") == "diretor":
        if (PASTA_ENSAIO / nome).exists():
            return Armazenamento(PASTA_ENSAIO, nome), True
        st.session_state.pop("ensaio", None)
    return armazenamento_real(), False


# ---------------------------------------------------------------- contexto
def ctx() -> Ctx:
    arm, ensaio = _armazenamento()
    cfg = roteiro.aplicar(configuracao.carregar(), arm)
    rodada.garantir_inicio(cfg, arm)
    est = temporada.estado(arm, cfg)
    snaps = arm.trimestres()
    ult = snaps[-1]
    n = est["reuniao"]
    rot = cfg.reuniao(n)
    nivel = temporada.nivel_efetivo(cfg.reunioes, est)
    reuniao = rodada.reuniao_atual(arm, n) if rot and est["fase"] != temporada.FECHADA else None
    modo = st.session_state.get("modo")
    diretor = modo == "diretor" and not st.session_state.get("ver_como_observador", False)
    return Ctx(cfg, arm, est, snaps, Banco.from_dict(ult["banco"]), ult["trimestre"], n, rot, nivel, reuniao,
               modo, diretor, ensaio)


def ano_tri(n: int) -> str:
    return f"Ano {(n - 1) // 4 + 1}, {(n - 1) % 4 + 1}º tri"


def data_br(iso: str | None) -> str:
    """'2027-03-12' → 'sex 12/03'. Texto livre passa direto."""
    if not iso:
        return ""
    try:
        from datetime import date

        d = date.fromisoformat(str(iso))
    except ValueError:
        return str(iso)
    dias = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
    return f"{dias[d.weekday()]} {d.day:02d}/{d.month:02d}"
