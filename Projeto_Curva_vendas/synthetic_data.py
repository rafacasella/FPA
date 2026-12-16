"""Dados SINTÉTICOS de lançamentos de loteamentos (todos fictícios).

Dois lançamentos "históricos" com curva de vendas em 7 períodos e um lançamento
"novo", ainda sem vendas, que o simulador projeta. Os números foram definidos à
mão e não representam nenhuma empresa ou empreendimento real.
"""

from __future__ import annotations

import pandas as pd


def historico_sintetico() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Empreendimento": "Lançamento A (histórico)",
                "Status": "Histórico",
                "Mês Lançamento": pd.Timestamp("2023-03-01"),
                "2º Mês": pd.Timestamp("2023-04-01"),
                "3º Mês": pd.Timestamp("2023-05-01"),
                "Total Lotes": 380,
                "bloq. lançamento": 20,
                "% de bloqueados": 20 / 380,
                "Lotes efetivos": 360,
                "Lotes incorporadora": 216,
                "Lotes parceiros": 144,
                "Vendas Lançamento": 150,
                "Vendas 2º Mês": 48,
                "Vendas 3º Mês": 30,
                "Vendas 4º Mês": 22,
                "Vendas 5º Mês": 15,
                "Vendas 6º Mês": 10,
                "Vendas 7º Mês": 7,
            },
            {
                "Empreendimento": "Lançamento B (histórico)",
                "Status": "Histórico",
                "Mês Lançamento": pd.Timestamp("2024-06-01"),
                "2º Mês": pd.Timestamp("2024-07-01"),
                "3º Mês": pd.Timestamp("2024-08-01"),
                "Total Lotes": 320,
                "bloq. lançamento": 20,
                "% de bloqueados": 20 / 320,
                "Lotes efetivos": 300,
                "Lotes incorporadora": 180,
                "Lotes parceiros": 120,
                "Vendas Lançamento": 128,
                "Vendas 2º Mês": 40,
                "Vendas 3º Mês": 24,
                "Vendas 4º Mês": 17,
                "Vendas 5º Mês": 12,
                "Vendas 6º Mês": 8,
                "Vendas 7º Mês": 5,
            },
            {
                "Empreendimento": "Lançamento C (novo)",
                "Status": "Novo",
                "Mês Lançamento": pd.Timestamp("2026-03-01"),
                "2º Mês": pd.Timestamp("2026-04-01"),
                "3º Mês": pd.Timestamp("2026-05-01"),
                "Total Lotes": 420,
                "bloq. lançamento": 20,
                "% de bloqueados": 20 / 420,
                "Lotes efetivos": 400,
                "Lotes incorporadora": 240,
                "Lotes parceiros": 160,
                "Vendas Lançamento": 0,
                "Vendas 2º Mês": 0,
                "Vendas 3º Mês": 0,
                "Vendas 4º Mês": 0,
                "Vendas 5º Mês": 0,
                "Vendas 6º Mês": 0,
                "Vendas 7º Mês": 0,
            },
        ]
    )
