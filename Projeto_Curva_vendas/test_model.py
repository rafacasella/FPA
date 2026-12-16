import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from model import (
    HORIZONTE_MAX,
    calcular_recebimentos,
    completar_horizonte,
    preparar_dados,
    projetar_lancamento,
    valor_contratado_por_mes,
)
from synthetic_data import historico_sintetico


@pytest.fixture(scope="module")
def dados():
    return preparar_dados(historico_sintetico())


@pytest.mark.parametrize("fator", [0.5, 0.75, 1.0, 1.25, 1.5])
def test_todo_o_estoque_e_vendido_em_7_periodos(dados, fator):
    projecao = projetar_lancamento(dados, fator)
    assert len(projecao["vendas_totais"]) == 7
    assert sum(projecao["vendas_totais"]) == projecao["total_lotes"]
    assert sum(projecao["vendas_incorporadora"]) == round(
        projecao["total_lotes"] * projecao["participacao"]
    )


@pytest.mark.parametrize("a_vista,p35", [(20, 40), (0, 0), (100, 0), (10, 70)])
def test_recebimentos_completos_somam_o_valor_contratado(dados, a_vista, p35):
    projecao = projetar_lancamento(dados, 1.0)
    lotes = completar_horizonte(projecao["vendas_totais"], HORIZONTE_MAX)
    preco = 300_000
    receb = calcular_recebimentos(lotes, a_vista, p35, preco, 0)
    assert math.isclose(sum(receb), projecao["total_lotes"] * preco, rel_tol=1e-9)


def test_horizonte_curto_nao_captura_todas_as_parcelas(dados):
    projecao = projetar_lancamento(dados, 1.0)
    curto = calcular_recebimentos(projecao["vendas_totais"], 20, 40, 300_000, 0)
    assert sum(curto) < projecao["total_lotes"] * 300_000 * 0.5


def test_desconto_so_incide_sobre_a_vista(dados):
    projecao = projetar_lancamento(dados, 1.0)
    lotes = completar_horizonte(projecao["vendas_totais"], HORIZONTE_MAX)
    sem = sum(valor_contratado_por_mes(lotes, 0, 50, 300_000, 0))
    com = sum(valor_contratado_por_mes(lotes, 0, 50, 300_000, 20))
    assert math.isclose(sem, com)  # sem vendas à vista, o desconto não muda nada


def test_validacao_rejeita_estoque_inconsistente():
    df = historico_sintetico()
    df.loc[0, "Lotes efetivos"] = 9999
    with pytest.raises(ValueError):
        preparar_dados(df)
