"""Estado salvo da partida: um arquivo JSON por trimestre fechado.

Guardar um arquivo por trimestre permite voltar uma rodada e montar o histórico.
Esta versão grava em disco. Para hospedar online, troque esta classe por uma que
grave num banco de dados gratuito (mesmos métodos).
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Armazenamento:
    def __init__(self, pasta: Path | str, partida: str = "temporada-1"):
        self.pasta = Path(pasta) / partida
        self.pasta.mkdir(parents=True, exist_ok=True)

    # ---- utilitários ----
    def _gravar(self, nome: str, dados: dict) -> None:
        fd, tmp = tempfile.mkstemp(dir=self.pasta, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.pasta / nome)

    def _ler(self, nome: str, padrao=None):
        p = self.pasta / nome
        if not p.exists():
            return padrao
        return json.loads(p.read_text(encoding="utf-8"))

    # ---- trimestres ----
    def trimestres(self) -> list[dict]:
        arquivos = sorted(self.pasta.glob("T*.json"))
        return [json.loads(a.read_text(encoding="utf-8")) for a in arquivos]

    def ultimo(self) -> dict | None:
        arquivos = sorted(self.pasta.glob("T*.json"))
        return json.loads(arquivos[-1].read_text(encoding="utf-8")) if arquivos else None

    def salvar_trimestre(self, n: int, dados: dict) -> None:
        dados = {**dados, "trimestre": n, "salvo_em": _agora()}
        self._gravar(f"T{n:02d}.json", dados)

    def atualizar_trimestre(self, n: int, dados: dict) -> None:
        self._gravar(f"T{n:02d}.json", dados)

    def voltar_rodada(self) -> int | None:
        """Apaga o último trimestre fechado (nunca a abertura T00). Devolve o trimestre que voltou a valer."""
        arquivos = sorted(self.pasta.glob("T*.json"))
        if len(arquivos) <= 1:
            return None
        arquivos[-1].unlink()
        self.limpar_reuniao()
        return len(arquivos) - 2

    def reiniciar(self) -> None:
        shutil.rmtree(self.pasta)
        self.pasta.mkdir(parents=True, exist_ok=True)

    # ---- reunião em andamento ----
    def reuniao(self) -> dict | None:
        return self._ler("reuniao.json")

    def salvar_reuniao(self, dados: dict) -> None:
        self._gravar("reuniao.json", dados)

    def limpar_reuniao(self) -> None:
        p = self.pasta / "reuniao.json"
        if p.exists():
            p.unlink()

    # ---- equipe ----
    def equipe(self) -> dict:
        return self._ler("equipe.json", {"membros": [], "presencas": {}})

    def salvar_equipe(self, dados: dict) -> None:
        self._gravar("equipe.json", dados)
