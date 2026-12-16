import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from finance import Premissas, construir_fluxo, payback, taxa_mensal, tir_anual, tir_mensal, vpl


def test_taxa_mensal_equivale_a_taxa_anual():
    assert math.isclose((1 + taxa_mensal(12)) ** 12, 1.12, rel_tol=1e-12)


def test_vpl_sem_desconto_e_soma_simples():
    assert vpl([-100, 50, 60], 0.0) == 10.0


def test_tir_mensal_caso_conhecido():
    # -100 hoje, +110 no mês seguinte -> 10% ao mês
    assert math.isclose(tir_mensal([-100, 110]), 0.10, abs_tol=1e-9)


def test_tir_none_sem_mudanca_de_sinal():
    assert tir_mensal([10, 20, 30]) is None
    assert tir_anual([-10, -20]) is None


def test_vpl_zero_na_tir():
    fluxos = [-1000, 300, 400, 500]
    assert abs(vpl(fluxos, tir_mensal(fluxos))) < 1e-6


def test_payback():
    assert payback([-100, 40, 40, 40]) == 3
    assert payback([-100, 10, 10]) is None
    assert payback([10, 10]) == 0


def test_payback_descontado_nao_e_menor_que_o_simples():
    fluxos = [-100, 30, 30, 30, 30, 30]
    assert payback(fluxos, taxa_mensal(30)) >= payback(fluxos)


def test_construir_fluxo_fecha_as_contas():
    premissas = Premissas(1000, 600, 6, 4.0, 2.0, 6.0, 10, 12)
    receb = [100.0] * 24
    vgv = [50.0] * 24
    fluxo = construir_fluxo(receb, vgv, premissas)
    assert fluxo.loc[0, "Terreno"] == -1000
    assert math.isclose(fluxo["Infraestrutura"].sum(), -600)
    assert math.isclose(fluxo["Administração"].sum(), -10 * 12)
    assert math.isclose(fluxo["Impostos"].sum(), -0.06 * sum(receb))
    custos = ["Terreno", "Infraestrutura", "Comissões", "Marketing", "Impostos", "Administração"]
    esperado = fluxo["Recebimentos"] + fluxo[custos].sum(axis=1)
    assert np.allclose(fluxo["Fluxo líquido"], esperado)
    assert math.isclose(fluxo["Fluxo acumulado"].iloc[-1], fluxo["Fluxo líquido"].sum())
