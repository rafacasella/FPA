"""Fluxo de caixa e indicadores de viabilidade (VPL, TIR, payback)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Premissas:
    """Premissas de custo do empreendimento (valores em R$)."""

    terreno: float
    infraestrutura: float
    prazo_obras_meses: int
    comissao_pct: float
    marketing_pct: float
    impostos_pct: float
    administracao_mensal: float
    administracao_meses: int


def taxa_mensal(taxa_anual_pct: float) -> float:
    """Converte taxa anual (%) em taxa mensal equivalente."""
    return (1 + taxa_anual_pct / 100) ** (1 / 12) - 1


def vpl(fluxos, taxa: float) -> float:
    """Valor presente líquido; o mês 0 não é descontado."""
    fluxos = np.asarray(fluxos, dtype=float)
    meses = np.arange(len(fluxos))
    return float(np.sum(fluxos / (1 + taxa) ** meses))


def tir_mensal(fluxos) -> float | None:
    """TIR mensal por bisseção; None quando não há mudança de sinal."""
    fluxos = np.asarray(fluxos, dtype=float)
    if not (fluxos < 0).any() or not (fluxos > 0).any():
        return None
    baixo, alto = -0.5, 1.0
    f_baixo, f_alto = vpl(fluxos, baixo), vpl(fluxos, alto)
    if f_baixo * f_alto > 0:
        return None
    for _ in range(200):
        meio = (baixo + alto) / 2
        f_meio = vpl(fluxos, meio)
        if f_baixo * f_meio <= 0:
            alto = meio
        else:
            baixo, f_baixo = meio, f_meio
    return (baixo + alto) / 2


def tir_anual(fluxos) -> float | None:
    mensal = tir_mensal(fluxos)
    return None if mensal is None else (1 + mensal) ** 12 - 1


def payback(fluxos, taxa: float = 0.0) -> int | None:
    """Primeiro mês em que o fluxo acumulado (descontado se taxa > 0) volta a zero."""
    fluxos = np.asarray(fluxos, dtype=float)
    descontados = fluxos / (1 + taxa) ** np.arange(len(fluxos))
    acumulado = np.cumsum(descontados)
    if acumulado.min() >= 0:
        return 0
    ponto_minimo = int(np.argmin(acumulado))
    retorno = np.where(acumulado[ponto_minimo:] >= 0)[0]
    return None if retorno.size == 0 else ponto_minimo + int(retorno[0])


def construir_fluxo(
    recebimentos: list[float],
    vgv_mensal: list[float],
    premissas: Premissas,
) -> pd.DataFrame:
    """Monta o fluxo de caixa mensal do projeto (mês 0 = mês do lançamento).

    Convenções: o terreno é pago no mês 0; a infraestrutura é diluída em partes
    iguais ao longo do prazo de obras; comissão e marketing incidem sobre o valor
    contratado no mês da venda; impostos incidem sobre os recebimentos.
    """
    horizonte = len(recebimentos)
    meses = np.arange(horizonte)
    receb = np.asarray(recebimentos, dtype=float)
    vgv = np.asarray(vgv_mensal, dtype=float)
    if len(vgv) != horizonte:
        raise ValueError("recebimentos e vgv_mensal precisam ter o mesmo tamanho.")

    terreno = np.zeros(horizonte)
    terreno[0] = -premissas.terreno
    obras = np.where(
        meses < premissas.prazo_obras_meses,
        -premissas.infraestrutura / max(premissas.prazo_obras_meses, 1),
        0.0,
    )
    admin = np.where(
        meses < premissas.administracao_meses, -premissas.administracao_mensal, 0.0
    )
    fluxo = pd.DataFrame(
        {
            "Mês": meses,
            "Recebimentos": receb,
            "Terreno": terreno,
            "Infraestrutura": obras,
            "Comissões": -vgv * premissas.comissao_pct / 100,
            "Marketing": -vgv * premissas.marketing_pct / 100,
            "Impostos": -receb * premissas.impostos_pct / 100,
            "Administração": admin,
        }
    )
    custos = ["Terreno", "Infraestrutura", "Comissões", "Marketing", "Impostos", "Administração"]
    fluxo["Fluxo líquido"] = fluxo["Recebimentos"] + fluxo[custos].sum(axis=1)
    fluxo["Fluxo acumulado"] = fluxo["Fluxo líquido"].cumsum()
    return fluxo


def resumo_anual(fluxo: pd.DataFrame) -> pd.DataFrame:
    """Agrega o fluxo mensal por ano de projeto (ano 1 = meses 0 a 11)."""
    agrupado = fluxo.assign(Ano=fluxo["Mês"] // 12 + 1).groupby("Ano")
    colunas = ["Recebimentos", "Terreno", "Infraestrutura", "Comissões",
               "Marketing", "Impostos", "Administração", "Fluxo líquido"]
    resumo = agrupado[colunas].sum()
    resumo["Fluxo acumulado"] = resumo["Fluxo líquido"].cumsum()
    return resumo.reset_index()
