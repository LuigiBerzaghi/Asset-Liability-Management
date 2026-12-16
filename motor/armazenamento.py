"""Estado salvo da partida, como documentos JSON com nome.

Documentos usados:
- T00, T01, ...      um por trimestre fechado (permite voltar rodada e montar o histórico)
- reuniao            a reunião em andamento (propostas, votos, passo da pauta)
- estado             a fase da temporada (pronta, andamento, fechada) e a versão
- restauro           ponto de restauração do último avanço
- equipe             membros e presença
- roteiro_ativo      qual versão do roteiro vale
- roteiro_v001, ...  versões do roteiro editadas no app
- diario             ajustes feitos pelo diretor

Dois lugares para guardar, com os mesmos métodos:
- BackendArquivos: pasta local (para rodar no computador e nos testes);
- BackendSupabase: tabela no Supabase (Postgres gratuito), para hospedar online
  sem perder o estado quando o Streamlit reinicia.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

PREFIXO_TRIMESTRE = "T"


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ErroArmazenamento(RuntimeError):
    """Falha ao ler ou gravar o estado."""


# ---------------------------------------------------------------- backends
class BackendArquivos:
    """Um arquivo .json por documento numa pasta."""

    tipo = "arquivos"

    def __init__(self, pasta: Path | str, partida: str = "temporada-1"):
        self.pasta = Path(pasta) / partida
        self.pasta.mkdir(parents=True, exist_ok=True)

    def ler(self, nome: str):
        p = self.pasta / f"{nome}.json"
        if not p.exists():
            return None
        return json.loads(p.read_text(encoding="utf-8"))

    def gravar(self, nome: str, dados) -> None:
        fd, tmp = tempfile.mkstemp(dir=self.pasta, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.pasta / f"{nome}.json")

    def apagar(self, nome: str) -> None:
        p = self.pasta / f"{nome}.json"
        if p.exists():
            p.unlink()

    def listar(self, prefixo: str = "") -> list[str]:
        return sorted(p.stem for p in self.pasta.glob(f"{prefixo}*.json"))

    def tudo(self) -> dict:
        return {nome: self.ler(nome) for nome in self.listar()}

    def limpar(self) -> None:
        shutil.rmtree(self.pasta)
        self.pasta.mkdir(parents=True, exist_ok=True)


class BackendSupabase:
    """Tabela `alm_docs (partida, nome, dados jsonb)` acessada pela API REST do Supabase.

    Esquema em supabase/esquema.sql. Lê todos os documentos da partida de uma vez
    por execução da página (uma chamada) e grava cada mudança na hora.
    """

    tipo = "supabase"
    TABELA = "alm_docs"

    def __init__(self, url: str, chave: str, partida: str = "temporada-1", sessao=None, timeout: float = 15):
        import requests  # dependência do próprio Streamlit

        self.base = url.rstrip("/") + f"/rest/v1/{self.TABELA}"
        self.partida = partida
        self.timeout = timeout
        self.s = sessao or requests.Session()
        self.s.headers.update({"apikey": chave, "Authorization": f"Bearer {chave}",
                               "Content-Type": "application/json"})
        self._cache: dict | None = None

    def _checar(self, r):
        if r.status_code >= 300:
            raise ErroArmazenamento(f"Supabase respondeu {r.status_code}: {r.text[:300]}")
        return r

    def _carregar(self) -> dict:
        if self._cache is None:
            r = self._checar(self.s.get(self.base, params={"partida": f"eq.{self.partida}", "select": "nome,dados"},
                                        timeout=self.timeout))
            self._cache = {linha["nome"]: linha["dados"] for linha in r.json()}
        return self._cache

    def ler(self, nome: str):
        return self._carregar().get(nome)

    def gravar(self, nome: str, dados) -> None:
        corpo = {"partida": self.partida, "nome": nome, "dados": dados, "atualizado_em": agora()}
        self._checar(self.s.post(self.base, params={"on_conflict": "partida,nome"}, data=json.dumps(corpo),
                                 headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
                                 timeout=self.timeout))
        self._carregar()[nome] = json.loads(json.dumps(dados))

    def apagar(self, nome: str) -> None:
        self._checar(self.s.delete(self.base, params={"partida": f"eq.{self.partida}", "nome": f"eq.{nome}"},
                                   timeout=self.timeout))
        self._carregar().pop(nome, None)

    def listar(self, prefixo: str = "") -> list[str]:
        return sorted(n for n in self._carregar() if n.startswith(prefixo))

    def tudo(self) -> dict:
        return {n: self._carregar()[n] for n in self.listar()}

    def limpar(self) -> None:
        self._checar(self.s.delete(self.base, params={"partida": f"eq.{self.partida}"}, timeout=self.timeout))
        self._cache = {}


# ---------------------------------------------------------------- fachada
class Armazenamento:
    """O que o resto do sistema usa. `Armazenamento(pasta)` grava em arquivos, como antes."""

    def __init__(self, pasta: Path | str | None = None, partida: str = "temporada-1", backend=None):
        if backend is None:
            if pasta is None:
                raise ValueError("Informe a pasta ou o backend.")
            backend = BackendArquivos(pasta, partida)
        self.b = backend

    @property
    def tipo(self) -> str:
        return self.b.tipo

    # ---- documentos genéricos ----
    def doc(self, nome: str, padrao=None):
        v = self.b.ler(nome)
        return padrao if v is None else v

    def salvar_doc(self, nome: str, dados) -> None:
        self.b.gravar(nome, dados)

    def apagar_doc(self, nome: str) -> None:
        self.b.apagar(nome)

    def listar(self, prefixo: str = "") -> list[str]:
        return self.b.listar(prefixo)

    def exportar(self) -> dict:
        return {"exportado_em": agora(), "documentos": self.b.tudo()}

    def importar(self, pacote: dict, limpar: bool = True) -> None:
        if limpar:
            self.b.limpar()
        for nome, dados in pacote.get("documentos", {}).items():
            self.b.gravar(nome, dados)

    # ---- trimestres ----
    def _nomes_trimestres(self) -> list[str]:
        return [n for n in self.listar(PREFIXO_TRIMESTRE) if n[1:].isdigit()]

    def trimestres(self) -> list[dict]:
        return [self.b.ler(n) for n in self._nomes_trimestres()]

    def ultimo(self) -> dict | None:
        nomes = self._nomes_trimestres()
        return self.b.ler(nomes[-1]) if nomes else None

    def trimestre(self, n: int) -> dict | None:
        return self.b.ler(f"T{n:02d}")

    def salvar_trimestre(self, n: int, dados: dict) -> None:
        self.b.gravar(f"T{n:02d}", {**dados, "trimestre": n, "salvo_em": agora()})

    def atualizar_trimestre(self, n: int, dados: dict) -> None:
        self.b.gravar(f"T{n:02d}", dados)

    def apagar_trimestre(self, n: int) -> None:
        if n == 0:
            raise ValueError("A abertura (T00) não pode ser apagada.")
        self.b.apagar(f"T{n:02d}")

    def voltar_rodada(self) -> int | None:
        """Apaga o último trimestre fechado (nunca a abertura T00). Devolve o trimestre que voltou a valer."""
        nomes = self._nomes_trimestres()
        if len(nomes) <= 1:
            return None
        self.b.apagar(nomes[-1])
        self.limpar_reuniao()
        return len(nomes) - 2

    def reiniciar(self, manter: tuple[str, ...] = ()) -> None:
        """Apaga a partida. `manter` = prefixos de documentos que sobrevivem (ex.: o roteiro editado)."""
        guardados = {n: self.b.ler(n) for n in self.listar() if any(n.startswith(p) for p in manter)}
        self.b.limpar()
        for n, d in guardados.items():
            self.b.gravar(n, d)

    # ---- reunião em andamento ----
    def reuniao(self) -> dict | None:
        return self.b.ler("reuniao")

    def salvar_reuniao(self, dados: dict) -> None:
        self.b.gravar("reuniao", dados)

    def limpar_reuniao(self) -> None:
        self.b.apagar("reuniao")

    # ---- equipe ----
    def equipe(self) -> dict:
        return self.doc("equipe", {"membros": [], "presencas": {}})

    def salvar_equipe(self, dados: dict) -> None:
        self.b.gravar("equipe", dados)


def copia_local(origem: Armazenamento, pasta: Path | str, partida: str) -> Armazenamento:
    """Cópia da partida numa pasta local (usada pelo modo ensaio)."""
    destino = Armazenamento(pasta, partida)
    destino.importar(origem.exportar())
    return destino
