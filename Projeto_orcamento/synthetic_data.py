"""Gerador de dados SINTÉTICOS para o dashboard de planejamento orçamentário.

Todos os nomes, códigos e valores abaixo são fictícios. Os números foram
definidos manualmente (curvas, sazonalidade e ruído) e NÃO foram calibrados com
dados de nenhuma empresa. A saída segue o mesmo esquema que o pipeline original
(planilha -> ETL -> SQLite) entregava ao dashboard.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

ANO = 2026
MESES_REALIZADOS = 10  # meses com "realizado" (jan..out); nov e dez só orçados
SEMENTE = 42

MESES_PT = {
    1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
    5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
    9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro",
}

# Empreendimentos fictícios. O dashboard simula cenários sobre A (vendas) e B (obras).
EMP_A, EMP_B, EMP_C = "1001", "1002", "1003"
NOMES = {
    EMP_A: "Empreendimento A",
    EMP_B: "Empreendimento B",
    EMP_C: "Empreendimento C",
    "0000": "Corporativo",
}
EMPRESA = "Empresa Demo S.A."

DEDUCOES_PCT = 0.035  # impostos diretos sobre a receita bruta


def _curva(valores: list[float]) -> np.ndarray:
    return np.array(valores, dtype=float)


def _linhas_orcamento() -> list[dict]:
    """Define as linhas do orçamento: 12 valores mensais POSITIVOS por linha."""
    m = np.arange(1, 13)

    vendas_a = _curva([3.4, 3.2, 3.5, 3.1, 2.9, 2.8, 2.5, 2.3, 2.0, 1.8, 1.5, 1.2]) * 1e6
    vendas_b = _curva([0.3, 0.5, 0.8, 1.1, 1.5, 1.9, 2.3, 2.6, 2.8, 3.0, 3.1, 3.2]) * 1e6
    vendas_c = np.where(m >= 7, 1.4e6 + (m - 7) * 0.35e6, 0.0)
    parcelas_a = np.linspace(1.10e6, 1.45e6, 12)
    parcelas_b = np.linspace(0.05e6, 0.60e6, 12)
    carteira = np.full(12, 0.16e6)

    obras_b = np.where(m <= 9, 2.4e6, 1.2e6)
    materiais_b = np.where(m <= 9, 0.9e6, 0.4e6)
    infra_b = np.where(m <= 7, 1.1e6, 0.0)
    infra_c = np.where((m >= 4) & (m <= 10), 0.8e6, 0.0)
    marketing = np.where(m == 6, 0.95e6, 0.32e6)
    marketing = np.where((m == 7) | (m == 8), 0.55e6, marketing)

    return [
        # (departamento, empreendimento, código, conta, valores)
        ("Comercial", EMP_A, "1.01.01.04", "Venda de lotes", vendas_a),
        ("Comercial", EMP_B, "1.01.01.04", "Venda de lotes", vendas_b),
        ("Comercial", EMP_C, "1.01.01.04", "Venda de lotes", vendas_c),
        ("Comercial", EMP_A, "1.01.01.02", "Recebimento de parcelas", parcelas_a),
        ("Comercial", EMP_B, "1.01.01.02", "Recebimento de parcelas", parcelas_b),
        ("Financeiro", "0000", "1.01.02.01", "Administração de carteira", carteira),
        ("Engenharia", EMP_B, "2.01.01.05", "Serviços Terceirizados e Empreiteiros", obras_b),
        ("Engenharia", EMP_B, "2.01.02.01", "Materiais de obra", materiais_b),
        ("Comercial", EMP_A, "2.02.01.01", "Comissões de venda", vendas_a * 0.045),
        ("Comercial", EMP_B, "2.02.01.01", "Comissões de venda", vendas_b * 0.045),
        ("Comercial", EMP_C, "2.02.01.01", "Comissões de venda", vendas_c * 0.045),
        ("Administrativo", "0000", "2.03.01.01", "Salários e encargos", np.full(12, 0.38e6)),
        ("Comercial", "0000", "2.03.01.01", "Salários e encargos", np.full(12, 0.29e6)),
        ("Engenharia", "0000", "2.03.01.01", "Salários e encargos", np.full(12, 0.44e6)),
        ("Financeiro", "0000", "2.03.01.01", "Salários e encargos", np.full(12, 0.23e6)),
        ("Jurídico", "0000", "2.03.01.01", "Salários e encargos", np.full(12, 0.13e6)),
        ("Marketing", "0000", "2.04.01.01", "Publicidade e marketing", marketing),
        ("Administrativo", "0000", "2.05.01.01", "Despesas administrativas", np.full(12, 0.19e6)),
        ("Jurídico", "0000", "2.05.02.01", "Serviços jurídicos e consultoria", np.full(12, 0.09e6)),
        ("Financeiro", "0000", "2.07.01.01", "Despesas financeiras", np.full(12, 0.12e6)),
        ("Engenharia", EMP_B, "2.08.01.01", "Investimentos em infraestrutura", infra_b),
        ("Engenharia", EMP_C, "2.08.01.01", "Investimentos em infraestrutura", infra_c),
    ]


def gerar_detalhe(semente: int = SEMENTE) -> pd.DataFrame:
    """Orçamento detalhado por linha e mês (receitas positivas, despesas negativas)."""
    rng = np.random.default_rng(semente)
    linhas = _linhas_orcamento()
    registros: list[dict] = []
    id_linha = 1
    for departamento, emp, codigo, conta, valores in linhas:
        id_linha += 1
        # Ruído leve na parte orçada (sazonalidade/arredondamento), reprodutível.
        orcado_base = np.round(valores * rng.normal(1.0, 0.015, 12), -2)
        despesa = codigo.startswith("2.")
        for mes in range(1, 13):
            orcado = -abs(orcado_base[mes - 1]) if despesa else orcado_base[mes - 1]
            if mes <= MESES_REALIZADOS and orcado != 0:
                fator = rng.normal(1.03, 0.05) if despesa else rng.normal(0.97, 0.06)
                realizado = round(orcado * max(fator, 0.5), -2)
            else:
                realizado = 0.0
            data_mes = pd.Timestamp(ANO, mes, 1)
            registros.append(
                {
                    "linha_planilha": id_linha,
                    "departamento": departamento,
                    "empresa": EMPRESA,
                    "codigo_empreendimento": emp,
                    "descricao_empreendimento": NOMES[emp],
                    "codigo": codigo,
                    "conta": conta,
                    "observacao": "",
                    "mes": data_mes,
                    "mes_label": f"{MESES_PT[mes]} {ANO}",
                    "tipo": "R",
                    "tag": "",
                    "orcado": float(orcado),
                    "realizado": float(realizado),
                }
            )
    dados = pd.DataFrame(registros)
    dados["desvio"] = dados["orcado"] - dados["realizado"]
    return dados


def _soma_codigos(df: pd.DataFrame, coluna: str, prefixos: tuple[str, ...]) -> pd.Series:
    mascara = df["codigo"].str.startswith(prefixos)
    return df[mascara].groupby("mes")[coluna].sum().abs()


def gerar_indicadores(detalhe: pd.DataFrame) -> pd.DataFrame:
    """Indicadores consolidados mensais, derivados do detalhe (mesma lógica das contas)."""
    meses = sorted(detalhe["mes"].unique())
    partes: list[pd.DataFrame] = []
    for coluna in ("orcado", "realizado"):
        receita = detalhe[detalhe["codigo"].str.startswith("1.")].groupby("mes")[coluna].sum()
        bruta = receita.reindex(meses).fillna(0.0)
        liquida = bruta * (1 - DEDUCOES_PCT)
        custos = (
            _soma_codigos(detalhe, coluna, ("2.01", "2.02")).reindex(meses).fillna(0.0)
        )
        opex = (
            _soma_codigos(detalhe, coluna, ("2.03", "2.04", "2.05")).reindex(meses).fillna(0.0)
        )
        fin = _soma_codigos(detalhe, coluna, ("2.06", "2.07")).reindex(meses).fillna(0.0)
        invest = _soma_codigos(detalhe, coluna, ("2.08",)).reindex(meses).fillna(0.0)
        margem = liquida - custos
        ebitda = margem - opex
        lucro = ebitda - fin
        saldo = lucro - invest
        # Linhas sem nenhum lançamento realizado ficam zeradas (meses futuros).
        if coluna == "realizado":
            ativo = detalhe.groupby("mes")["realizado"].apply(lambda s: (s != 0).any())
            ativo = ativo.reindex(meses).fillna(False)
            for serie in (bruta, liquida, margem, ebitda, lucro, saldo):
                serie[~ativo] = 0.0
        acumulado = saldo.cumsum()
        if coluna == "realizado":
            acumulado[~ativo] = 0.0
        series = {
            "Receita operacional bruta": bruta,
            "Receita operacional líquida": liquida,
            "Margem de contribuição": margem,
            "EBITDA": ebitda,
            "Lucro líquido": lucro,
            "Saldo final": saldo,
            "Saldo acumulado": acumulado,
        }
        for nome, serie in series.items():
            partes.append(
                pd.DataFrame(
                    {"indicador": nome, "mes": serie.index, coluna: serie.values}
                )
            )
    longo = pd.concat(partes, ignore_index=True)
    indicadores = (
        longo.groupby(["indicador", "mes"], as_index=False)
        .agg({"orcado": "sum", "realizado": "sum"})
    )
    indicadores["mes_label"] = indicadores["mes"].dt.month.map(MESES_PT) + f" {ANO}"
    indicadores["desvio"] = indicadores["orcado"] - indicadores["realizado"]
    return indicadores[["indicador", "mes", "mes_label", "orcado", "realizado", "desvio"]]


def gerar_dados(semente: int = SEMENTE) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Retorna (detalhe, indicadores) sintéticos e reprodutíveis."""
    detalhe = gerar_detalhe(semente)
    return detalhe, gerar_indicadores(detalhe)


if __name__ == "__main__":
    det, ind = gerar_dados()
    pd.set_option("display.width", 200, "display.float_format", "{:,.0f}".format)
    resumo = ind.pivot(index="mes", columns="indicador", values="orcado")
    print(resumo[["Receita operacional bruta", "EBITDA", "Lucro líquido", "Saldo final", "Saldo acumulado"]])
    print("linhas de detalhe:", len(det), "| contas:", det["conta"].nunique())
