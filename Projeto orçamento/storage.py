"""Camada de armazenamento em SQLite (sincronização idempotente).

Mesma ideia do pipeline original: gerar/ler os dados, calcular um hash
SHA-256 do conteúdo e só reescrever o banco quando algo mudou, dentro de uma
transação com rollback em caso de erro.
"""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import sqlite3
import tempfile

import pandas as pd

CAMINHO_BANCO = Path(tempfile.gettempdir()) / "orcamento_demo.db"


def _impressao_digital(*tabelas: pd.DataFrame) -> str:
    resumo = sha256()
    for tabela in tabelas:
        resumo.update(tabela.to_csv(index=False).encode("utf-8"))
    return resumo.hexdigest()


def sincronizar_e_carregar(
    detalhe: pd.DataFrame,
    indicadores: pd.DataFrame,
    caminho_banco: Path = CAMINHO_BANCO,
) -> tuple[pd.DataFrame, pd.DataFrame, bool]:
    """Grava os dados no SQLite só se mudaram e devolve (detalhe, indicadores, recarregou)."""
    impressao = _impressao_digital(detalhe, indicadores)
    recarregou = False

    with sqlite3.connect(caminho_banco) as conexao:
        conexao.execute(
            "CREATE TABLE IF NOT EXISTS metadata (chave TEXT PRIMARY KEY, valor TEXT NOT NULL)"
        )
        registro = conexao.execute(
            "SELECT valor FROM metadata WHERE chave = 'sha256'"
        ).fetchone()
        tabelas = {
            linha[0]
            for linha in conexao.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        precisa_recarregar = (
            registro is None
            or registro[0] != impressao
            or not {"orcamento_mensal", "indicadores"} <= tabelas
        )

        if precisa_recarregar:
            try:
                conexao.execute("BEGIN IMMEDIATE")
                conexao.execute("DROP TABLE IF EXISTS orcamento_mensal")
                conexao.execute("DROP TABLE IF EXISTS indicadores")
                for nome, tabela in (
                    ("orcamento_mensal", detalhe),
                    ("indicadores", indicadores),
                ):
                    copia = tabela.copy()
                    copia["mes"] = copia["mes"].dt.strftime("%Y-%m-%d")
                    copia.to_sql(nome, conexao, index=False)
                conexao.execute(
                    "INSERT INTO metadata (chave, valor) VALUES ('sha256', ?) "
                    "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor",
                    (impressao,),
                )
                conexao.commit()
                recarregou = True
            except Exception:
                conexao.rollback()
                raise

        detalhe_db = pd.read_sql_query(
            "SELECT * FROM orcamento_mensal ORDER BY linha_planilha, mes", conexao
        )
        indicadores_db = pd.read_sql_query(
            "SELECT * FROM indicadores ORDER BY indicador, mes", conexao
        )

    for tabela in (detalhe_db, indicadores_db):
        tabela["mes"] = pd.to_datetime(tabela["mes"])
    return detalhe_db, indicadores_db, recarregou
