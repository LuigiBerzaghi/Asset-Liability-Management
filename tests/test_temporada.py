"""Ciclo da temporada, roteiro editável, simulação, linha de emergência e armazenamento."""
import json

import pytest

from motor import configuracao, rodada, roteiro, simulador, temporada
from motor.armazenamento import Armazenamento, BackendSupabase
from motor.modelos import Banco
from motor.simulacao import rodar_trimestre


@pytest.fixture
def jogo(tmp_path):
    cfg = configuracao.carregar()
    arm = Armazenamento(tmp_path)
    rodada.garantir_inicio(cfg, arm)
    return cfg, arm


def _jogar_ate(cfg, arm, n):
    """Fecha e avança até a reunião n ficar pronta."""
    while temporada.estado(arm)["reuniao"] < n:
        est = temporada.estado(arm)
        if est["fase"] == temporada.PRONTA:
            temporada.comecar(cfg, arm)
        est = temporada.estado(arm)
        if est["fase"] == temporada.ANDAMENTO:
            if temporada.libera(cfg.reunioes, est["reuniao"]) and not est.get("novidade_liberada"):
                temporada.liberar(cfg, arm)
            temporada.fechar(cfg, arm)
        temporada.avancar(cfg, arm)


def test_ciclo_basico_avancar_e_desfazer(jogo):
    cfg, arm = jogo
    est = temporada.estado(arm)
    assert (est["reuniao"], est["fase"]) == (1, "pronta")
    assert temporada.botao_principal(cfg.reunioes, est) == ("comecar", "Começar a R1")
    with pytest.raises(temporada.ErroTemporada):
        temporada.avancar(cfg, arm)  # não dá para avançar sem fechar
    temporada.comecar(cfg, arm)
    snap = temporada.fechar(cfg, arm)
    assert snap["trimestre"] == 1 and temporada.estado(arm)["fase"] == "fechada"
    assert temporada.botao_principal(cfg.reunioes, temporada.estado(arm))[1] == "Avançar para a R2"
    prev = temporada.previa_avanco(cfg, temporada.estado(arm))
    assert prev["numero"] == 2 and prev["dilemas"]
    temporada.avancar(cfg, arm)
    est = temporada.estado(arm)
    assert (est["reuniao"], est["fase"]) == (2, "pronta")
    assert temporada.pode_desfazer_avanco(arm, est)
    temporada.desfazer_avanco(cfg, arm)
    est = temporada.estado(arm)
    assert (est["reuniao"], est["fase"]) == (1, "fechada")
    assert arm.ultimo()["trimestre"] == 1  # o fechamento da R1 continua salvo


def test_versao_recusa_aba_atrasada(jogo):
    cfg, arm = jogo
    v = temporada.estado(arm)["versao"]
    temporada.comecar(cfg, arm, versao=v)
    with pytest.raises(temporada.ErroTemporada):
        temporada.cancelar_inicio(cfg, arm, versao=v)  # versão velha


def test_novidade_so_abre_no_clique(jogo):
    cfg, arm = jogo
    _jogar_ate(cfg, arm, 3)
    est = temporada.estado(arm)
    assert temporada.libera(cfg.reunioes, 3)
    assert temporada.nivel_efetivo(cfg.reunioes, est) == 0  # avançar não libera
    temporada.comecar(cfg, arm)
    est = temporada.estado(arm)
    assert temporada.nivel_efetivo(cfg.reunioes, est) == 0
    assert temporada.botao_principal(cfg.reunioes, est)[0] == "liberar"
    nov = temporada.novidade(cfg.reunioes, 3)
    assert "aplicação interbancária" in nov["operacoes"]
    temporada.liberar(cfg, arm)
    assert temporada.nivel_efetivo(cfg.reunioes, temporada.estado(arm)) == 1
    assert any(e["acao"] == "Novidade liberada" for e in roteiro.diario(arm))


def test_reabrir_devolve_propostas(jogo):
    cfg, arm = jogo
    temporada.comecar(cfg, arm)
    st = rodada.reuniao_atual(arm, 1)
    p = rodada.nova_proposta(st, cfg.eventos["credito-5mi"]["proposta"], origem="evento:credito-5mi")
    p["votos_sim"], p["votos_nao"] = 4, 1
    arm.salvar_reuniao(st)
    temporada.fechar(cfg, arm)
    temporada.reabrir(cfg, arm)
    est = temporada.estado(arm)
    assert est["fase"] == "andamento" and arm.ultimo()["trimestre"] == 0
    st = arm.reuniao()
    assert st["propostas"][0]["votos_sim"] == 4


def test_fechar_sem_decisoes(jogo):
    cfg, arm = jogo
    temporada.comecar(cfg, arm)
    st = rodada.reuniao_atual(arm, 1)
    p = rodada.nova_proposta(st, cfg.eventos["credito-5mi"]["proposta"], origem="evento:credito-5mi")
    p["votos_sim"] = 5
    arm.salvar_reuniao(st)
    snap = temporada.fechar(cfg, arm, sem_decisoes=True)
    assert not snap["decisoes"][0]["aprovada"]


def test_roteiro_editado_versao_e_passado_travado(jogo):
    cfg, arm = jogo
    _jogar_ate(cfg, arm, 3)
    est = temporada.estado(arm)
    lim = roteiro.primeira_editavel(est)
    assert lim == 3
    novo = roteiro.editar(cfg.reunioes, 5, lim, cdi=0.16, copom="Copom sobe 1,5 ponto")
    k, _ = roteiro.salvar_versao(cfg, arm, est, novo, motivo="crise mais forte")
    assert k == 1 and cfg.reuniao(5)["cdi"] == 0.16
    with pytest.raises(roteiro.ErroRoteiro):
        roteiro.editar(cfg.reunioes, 2, lim, aula="outra")
    mexido = [dict(r) for r in cfg.reunioes]
    mexido[0]["aula"] = "mudei o passado"
    with pytest.raises(roteiro.ErroRoteiro):
        roteiro.salvar_versao(cfg, arm, est, mexido)
    # recarregar a configuração aplica a versão ativa
    cfg2 = roteiro.aplicar(configuracao.carregar(), arm)
    assert cfg2.versao_roteiro == 1 and cfg2.reuniao(5)["cdi"] == 0.16
    assert roteiro.versoes(arm)[0]["motivo"] == "crise mais forte"


def test_juntar_inserir_remover_e_restaurar(jogo):
    cfg, arm = jogo
    est = temporada.estado(arm)
    lim = roteiro.primeira_estrutural(est)
    menor = roteiro.juntar(cfg.reunioes, 10, lim)
    assert len(menor) == 11 and "Retrospectiva" not in menor[9]["aula"]
    assert menor[9]["aula"].startswith("Comparar formas")
    roteiro.salvar_versao(cfg, arm, est, menor, motivo="semestre mais curto", acao="Reuniões juntadas")
    assert len(cfg.reunioes) == 11
    maior = roteiro.inserir_apos(cfg.reunioes, 6, lim)
    assert len(maior) == 12 and maior[6]["aula"].startswith("Reunião extra")
    menos = roteiro.remover(maior, 7, lim)
    assert len(menos) == 11
    roteiro.restaurar(cfg, arm, est, 0, motivo="voltar ao original")
    assert len(cfg.reunioes) == 12 and cfg.versao_roteiro == 2


def test_evento_extra_entra_no_fechamento(jogo):
    cfg, arm = jogo
    est = temporada.estado(arm)
    ev = roteiro.novo_evento_extra(cfg, 1, "choque", "Boato no grupo da faculdade", "Clientes sacam.", "saque", 8)
    novo = roteiro.incluir_evento(cfg.reunioes, 1, roteiro.primeira_editavel(est), ev)
    roteiro.salvar_versao(cfg, arm, est, novo, extras={**roteiro.eventos_extra(cfg), ev["id"]: ev},
                          motivo="notícia real", acao="Evento extra")
    temporada.comecar(cfg, arm)
    snap = temporada.fechar(cfg, arm)
    assert ev["id"] in snap["choques"]
    assert snap["resultado"]["saques_pct"] == pytest.approx(0.08)


def test_simulacao_temporada_inteira(jogo):
    cfg, arm = jogo
    diag = simulador.diagnostico(cfg, Banco.from_dict(arm.ultimo()["banco"]), 1)
    assert set(diag["perfis"]) == {"parada", "cautelosa", "arriscada"}
    assert all(len(l) == 12 for l in diag["perfis"].values())
    # a R4 tem dor: com a turma parada a margem cai, então não há alerta para ela
    assert not any(a.startswith("R4:") for a in diag["alertas"])


def test_linha_de_emergencia_mantem_balanco_fechado():
    cfg = configuracao.carregar()
    b = cfg.banco_inicial()
    b2, res = rodar_trimestre(b, 0.14, [], [{"tipo": "saque", "pct": 0.5}])
    assert b2.caixa == 0 and b2.emergencia > 0 and res.emergencia_tomada == pytest.approx(b2.emergencia)
    assert abs(b2.ativo - (b2.passivo + b2.patrimonio)) < 1e-9
    b3, res3 = rodar_trimestre(b2, 0.14)
    assert res3.despesas["emergencia"] > 0


class _Resp:
    def __init__(self, status=200, dados=None):
        self.status_code, self._d, self.text = status, dados, ""

    def json(self):
        return self._d


class _SessaoFalsa:
    """Imita a API REST do Supabase com um dicionário."""

    def __init__(self):
        self.headers, self.linhas, self.chamadas = {}, {}, 0

    def get(self, url, params, timeout):
        self.chamadas += 1
        p = params["partida"][3:]
        return _Resp(dados=[{"nome": n, "dados": d} for (pp, n), d in self.linhas.items() if pp == p])

    def post(self, url, params, data, headers, timeout):
        c = json.loads(data)
        self.linhas[(c["partida"], c["nome"])] = c["dados"]
        return _Resp(201)

    def delete(self, url, params, timeout):
        p = params["partida"][3:]
        nome = params.get("nome", "eq.")[3:]
        for k in [k for k in self.linhas if k[0] == p and (not nome or k[1] == nome)]:
            del self.linhas[k]
        return _Resp(204)


def test_supabase_mesmo_comportamento():
    s = _SessaoFalsa()
    arm = Armazenamento(backend=BackendSupabase("https://x.supabase.co", "chave", sessao=s))
    cfg = configuracao.carregar()
    rodada.garantir_inicio(cfg, arm)
    temporada.comecar(cfg, arm)
    temporada.fechar(cfg, arm)
    temporada.avancar(cfg, arm)
    # uma leitura nova (outra execução da página) vê o mesmo estado, com uma chamada só
    arm2 = Armazenamento(backend=BackendSupabase("https://x.supabase.co", "chave", sessao=s))
    antes = s.chamadas
    assert temporada.estado(arm2)["reuniao"] == 2
    assert [t["trimestre"] for t in arm2.trimestres()] == [0, 1]
    assert s.chamadas == antes + 1
