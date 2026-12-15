"""Testes do motor contra os números do planejamento."""
import pytest

from motor import ErroOperacao, checar_identidade, rodar_trimestre
from motor import configuracao, metricas, rodada
from motor.armazenamento import Armazenamento


@pytest.fixture()
def cfg():
    return configuracao.carregar()


def test_configuracao_sem_erros(cfg):
    assert cfg.erros == []
    assert len(cfg.reunioes) == 12


def test_balanco_inicial_fecha(cfg):
    b = cfg.banco_inicial()
    assert b.ativo == pytest.approx(100)
    assert b.passivo == pytest.approx(80)
    assert checar_identidade(b) == pytest.approx(0)


def test_margem_inicial_085_por_trimestre(cfg):
    """Plano: lucro de cerca de R$ 3,4 mi por ano com CDI a 14% (ROE de 17%)."""
    b = cfg.banco_inicial()
    assert metricas.margem_prevista(b)["margem"] == pytest.approx(0.85)
    _, res = rodar_trimestre(b, 0.14)
    assert res.margem == pytest.approx(0.85)
    assert res.lucro * 4 / b.patrimonio == pytest.approx(0.17)


def test_carteira_herdada_devolve_625_por_trimestre(cfg):
    b = cfg.banco_inicial()
    novo, res = rodar_trimestre(b, 0.14)
    assert res.amortizacoes == pytest.approx(6.25)
    assert novo.emprestimos[0].saldo == pytest.approx(68.75)
    assert novo.caixa == pytest.approx(10 + 3.1875 + 6.25 - 0.5)


def test_cada_ponto_de_cdi_custa_cerca_de_05_por_ano(cfg):
    """Plano: cada +1% de CDI reduz a margem em cerca de R$ 0,5 mi por ano."""
    b = cfg.banco_inicial()
    _, base = rodar_trimestre(b, 0.14)
    _, alta = rodar_trimestre(b, 0.15)
    assert (base.margem - alta.margem) * 4 == pytest.approx(0.6, abs=0.1)


def test_credito_da_r1_rende_021_por_trimestre(cfg):
    b = cfg.banco_inicial()
    op = {**cfg.eventos["credito-5mi"]["proposta"], "id": "R1-P1"}
    novo, res = rodar_trimestre(b, 0.14, [op])
    assert res.receitas["R1-P1"] == pytest.approx(0.2125)
    assert res.margem == pytest.approx(0.85 + 0.2125)
    assert checar_identidade(novo) == pytest.approx(0)


def test_credito_sem_caixa_e_recusado(cfg):
    b = cfg.banco_inicial()
    with pytest.raises(ErroOperacao):
        rodar_trimestre(b, 0.14, [{"tipo": "credito", "valor": 50, "taxa": 0.17, "trimestres": 12}])


def test_concorrente_pagando_mais_provoca_saques(cfg):
    b = cfg.banco_inicial()
    _, res = rodar_trimestre(b, 0.14, concorrencia=1.00)
    assert res.saques_pct == pytest.approx(0.04)
    _, igual = rodar_trimestre(b, 0.14, [{"tipo": "taxa_depositos", "pct_cdi": 1.0}], concorrencia=1.00)
    assert igual.saques == pytest.approx(0)
    assert igual.margem < res.margem  # pagar mais custa margem


def test_calote_sai_do_patrimonio(cfg):
    b = cfg.banco_inicial()
    novo, res = rodar_trimestre(b, 0.145, choques=[{"tipo": "calote", "valor": 0.3, "emprestimo": "herdados"}])
    assert res.perdas_credito == pytest.approx(0.3)
    assert res.lucro == pytest.approx(res.margem - 0.3)
    assert checar_identidade(novo) == pytest.approx(0)


def test_lft_vence_no_oitavo_trimestre(cfg):
    b = cfg.banco_inicial()
    for _ in range(8):
        b, res = rodar_trimestre(b, 0.14)
    assert b.titulos == []
    assert res.vencimentos_titulos > 15


def test_temporada_inteira_sem_decisoes_fecha_o_balanco(cfg):
    b = cfg.banco_inicial()
    for r in cfg.reunioes:
        b, _ = rodar_trimestre(b, r["cdi"])
        assert checar_identidade(b) == pytest.approx(0, abs=1e-6)
    assert b.total_emprestimos == pytest.approx(0)


def test_rodada_completa_com_votacao_e_voltar(cfg, tmp_path):
    arm = Armazenamento(tmp_path)
    rodada.garantir_inicio(cfg, arm)
    st = rodada.reuniao_atual(arm)
    assert st["reuniao"] == 1
    p = rodada.nova_proposta(st, cfg.eventos["credito-5mi"]["proposta"], origem="evento:credito-5mi")
    p["votos_sim"], p["votos_nao"] = 4, 2
    empate = rodada.nova_proposta(st, {"tipo": "taxa_depositos", "pct_cdi": 1.0}, origem="operacoes")
    empate["votos_sim"], empate["votos_nao"] = 3, 3
    assert rodada.validar(cfg, arm, st) is None
    snap = rodada.fechar(cfg, arm, st)
    assert snap["trimestre"] == 1
    assert [d["aprovada"] for d in snap["decisoes"]] == [True, False]
    assert "0,21" in snap["decisoes"][0]["aconteceu"]
    assert snap["resultado"]["margem"] == pytest.approx(1.0625)
    assert rodada.reuniao_atual(arm)["reuniao"] == 2
    assert arm.voltar_rodada() == 0
    assert rodada.reuniao_atual(arm)["reuniao"] == 1


def test_r2_concorrente_sem_reacao_perde_4_por_cento(cfg, tmp_path):
    arm = Armazenamento(tmp_path)
    rodada.garantir_inicio(cfg, arm)
    rodada.fechar(cfg, arm, rodada.reuniao_atual(arm))
    snap = rodada.fechar(cfg, arm, rodada.reuniao_atual(arm))
    assert snap["resultado"]["saques_pct"] == pytest.approx(0.04)
