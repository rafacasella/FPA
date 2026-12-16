"""Modelo de curva de vendas e recebimentos de um lançamento de loteamento."""

from __future__ import annotations

import math

import pandas as pd

PERIODOS = [
    "Lançamento",
    "2º Mês",
    "3º Mês",
    "4º Mês",
    "5º Mês",
    "6º Mês",
    "7º Mês",
]
COLUNAS_VENDAS = [f"Vendas {periodo}" for periodo in PERIODOS]
PERIODOS_COM_DISTRIBUICAO = 4  # períodos finais que absorvem o estoque restante
VENDAS_3_MES_BASE = 40  # premissa: lotes vendidos no 3º período no cenário base
LOTES_REFERENCIA_INICIAIS = [180, 70, 38]  # curva de referência (premissa comercial)

PARCELAS_35X = 35
PARCELAS_160X = 160
# Última parcela possível: venda no 7º período (índice 6) + 160 parcelas = índice 166.
HORIZONTE_MAX = len(PERIODOS) - 1 + PARCELAS_160X + 1  # 167 meses (índices 0..166)
HORIZONTE_CURTO = len(PERIODOS)


def arredondar_lotes(valor: float) -> int:
    return int(math.floor(valor + 0.5))


def distribuir_lotes_por_pagamento(
    total_lotes: int,
    percentual_a_vista: int,
    percentual_35x: int,
) -> tuple[int, int, int]:
    lotes_a_vista = arredondar_lotes(total_lotes * percentual_a_vista / 100)
    lotes_35x = arredondar_lotes(total_lotes * percentual_35x / 100)
    lotes_160x = total_lotes - lotes_a_vista - lotes_35x
    return lotes_a_vista, lotes_35x, lotes_160x


def distribuir_estoque_restante(
    estoque_restante: int,
    quantidade_periodos: int,
) -> list[int]:
    lotes_base, sobra = divmod(estoque_restante, quantidade_periodos)
    return [
        lotes_base + (1 if indice < sobra else 0)
        for indice in range(quantidade_periodos)
    ]


def projetar_vendas_com_liquidacao(
    projecao_inicial: list[int],
    total_lotes: int,
    quantidade_periodos: int,
) -> list[int]:
    """Vende o estoque na ordem dos períodos iniciais e liquida o restante.

    Hipótese do modelo: TODO o estoque é vendido dentro dos 7 períodos. O que
    muda entre cenários é a velocidade (o ritmo) das vendas, não o volume total.
    """
    vendas = []
    estoque_restante = total_lotes
    for lotes in projecao_inicial:
        lotes_no_estoque = min(lotes, estoque_restante)
        vendas.append(lotes_no_estoque)
        estoque_restante -= lotes_no_estoque
    vendas.extend(
        distribuir_estoque_restante(estoque_restante, quantidade_periodos)
    )
    return vendas


def distribuir_vendas_incorporadora(
    lotes_por_periodo: list[int],
    participacao: float,
) -> list[int]:
    """Aloca a parte da incorporadora preservando o total arredondado."""
    lotes_inc = [math.floor(lotes * participacao) for lotes in lotes_por_periodo]
    total_inc = arredondar_lotes(sum(lotes_por_periodo) * participacao)
    unidades_restantes = total_inc - sum(lotes_inc)
    periodos_prioritarios = sorted(
        range(len(lotes_por_periodo)),
        key=lambda indice: (
            lotes_por_periodo[indice] * participacao - lotes_inc[indice]
        ),
        reverse=True,
    )
    for indice in periodos_prioritarios[:unidades_restantes]:
        lotes_inc[indice] += 1
    return lotes_inc


def completar_horizonte(lotes: list[int], horizonte: int) -> list[int]:
    """Estende a lista de vendas com zeros até o horizonte (sem novas vendas)."""
    if horizonte < len(lotes):
        return list(lotes[:horizonte])
    return list(lotes) + [0] * (horizonte - len(lotes))


def calcular_recebimentos(
    lista_lotes: list[int],
    percentual_a_vista: int,
    percentual_35x: int,
    preco_lote: float,
    desconto_a_vista: float = 0,
) -> list[float]:
    """Caixa por período: à vista, entrada de 10% e parcelas dos contratos.

    A lista pode ser mais longa que os 7 períodos de venda (com zeros): assim
    as parcelas de 35x e 160x são acompanhadas até o fim do horizonte.
    """
    perfis = [
        distribuir_lotes_por_pagamento(lotes, percentual_a_vista, percentual_35x)
        for lotes in lista_lotes
    ]
    horizonte = len(lista_lotes)
    recebimentos = [0.0] * horizonte

    for mes_venda, (lotes_a_vista, lotes_35x, lotes_160x) in enumerate(perfis):
        if not (lotes_a_vista or lotes_35x or lotes_160x):
            continue
        recebimentos[mes_venda] += preco_lote * (
            lotes_a_vista * (1 - desconto_a_vista / 100)
            + 0.1 * (lotes_35x + lotes_160x)
        )
        for mes_recebimento in range(mes_venda + 1, horizonte):
            meses_desde_venda = mes_recebimento - mes_venda
            if meses_desde_venda <= PARCELAS_35X:
                recebimentos[mes_recebimento] += (
                    lotes_35x * preco_lote * 0.9 / PARCELAS_35X
                )
            if meses_desde_venda <= PARCELAS_160X:
                recebimentos[mes_recebimento] += (
                    lotes_160x * preco_lote * 0.9 / PARCELAS_160X
                )
    return recebimentos


def valor_contratado_por_mes(
    lista_lotes: list[int],
    percentual_a_vista: int,
    percentual_35x: int,
    preco_lote: float,
    desconto_a_vista: float = 0,
) -> list[float]:
    """Valor geral de vendas (VGV) contratado em cada mês, já com o desconto à vista."""
    valores = []
    for lotes in lista_lotes:
        a_vista, n35, n160 = distribuir_lotes_por_pagamento(
            lotes, percentual_a_vista, percentual_35x
        )
        valores.append(
            preco_lote * (a_vista * (1 - desconto_a_vista / 100) + n35 + n160)
        )
    return valores


def preparar_dados(df: pd.DataFrame) -> dict:
    """Valida a tabela de lançamentos e extrai histórico, taxa e pesos."""
    colunas_numericas = [
        "Total Lotes",
        "Lotes efetivos",
        "Lotes incorporadora",
        *COLUNAS_VENDAS,
    ]
    colunas_necessarias = ["Empreendimento", "Status", *colunas_numericas]
    ausentes = sorted(set(colunas_necessarias) - set(df.columns))
    if ausentes:
        raise ValueError(
            "A tabela de lançamentos não contém as colunas obrigatórias: "
            + ", ".join(ausentes)
        )
    df = df.copy()
    if df[colunas_necessarias].isna().any().any():
        raise ValueError("A tabela contém valores vazios nas colunas necessárias.")

    for coluna in colunas_numericas:
        df[coluna] = pd.to_numeric(df[coluna], errors="coerce")
    if df[colunas_numericas].isna().any().any():
        raise ValueError("A tabela contém valores não numéricos em lotes ou vendas.")
    if (df[colunas_numericas] < 0).any().any():
        raise ValueError("A tabela não pode conter valores negativos.")

    estoque_invalido = (
        (df["Lotes efetivos"] > df["Total Lotes"])
        | (df["Lotes incorporadora"] > df["Lotes efetivos"])
    )
    if estoque_invalido.any():
        raise ValueError(
            "Os lotes efetivos e da incorporadora devem ser menores ou iguais "
            "ao total de lotes."
        )

    historico = df[
        (df["Status"] == "Histórico") & (df["Vendas Lançamento"] > 0)
    ].copy()
    if historico.empty or historico["Lotes efetivos"].sum() <= 0:
        raise ValueError(
            "Não há histórico de vendas com estoque efetivo válido para calcular "
            "a taxa de conversão."
        )
    totais_por_periodo = [float(historico[c].sum()) for c in COLUNAS_VENDAS]
    total_historico = sum(totais_por_periodo)
    if total_historico <= 0:
        raise ValueError("O histórico não contém vendas nos sete períodos.")

    novos = df[df["Status"] == "Novo"]
    if len(novos) != 1:
        raise ValueError("Esperava encontrar exatamente um lançamento 'Novo'.")
    novo = novos.iloc[0]
    if novo["Lotes efetivos"] <= 0:
        raise ValueError("O lançamento novo precisa ter estoque efetivo maior que zero.")
    if sum(float(novo[c]) for c in COLUNAS_VENDAS) != 0:
        raise ValueError("O lançamento novo deve estar sem vendas realizadas.")

    return {
        "historicos": historico,
        "novo": novo,
        "taxa_conversao": total_historico / float(historico["Lotes efetivos"].sum()),
        "pesos": [total / total_historico for total in totais_por_periodo],
    }


def projetar_lancamento(dados: dict, multiplicador: float) -> dict:
    """Projeta as vendas do lançamento novo nos 7 períodos para um cenário de demanda."""
    novo = dados["novo"]
    total_lotes = int(novo["Lotes efetivos"])
    participacao = float(novo["Lotes incorporadora"] / novo["Lotes efetivos"])
    total_base = float(total_lotes * dados["taxa_conversao"])
    peso_lancamento, peso_segundo_mes = dados["pesos"][:2]

    total_ajustado = total_base * multiplicador
    projecao_inicial = [
        arredondar_lotes(total_ajustado * peso)
        for peso in (peso_lancamento, peso_segundo_mes)
    ]
    projecao_inicial.append(arredondar_lotes(VENDAS_3_MES_BASE * multiplicador))
    vendas_totais = projetar_vendas_com_liquidacao(
        projecao_inicial, total_lotes, PERIODOS_COM_DISTRIBUICAO
    )
    return {
        "total_lotes": total_lotes,
        "participacao": participacao,
        "vendas_totais": vendas_totais,
        "vendas_incorporadora": distribuir_vendas_incorporadora(
            vendas_totais, participacao
        ),
        "vendas_referencia": projetar_vendas_com_liquidacao(
            LOTES_REFERENCIA_INICIAIS, total_lotes, PERIODOS_COM_DISTRIBUICAO
        ),
    }
