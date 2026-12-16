"""Dados SINTÉTICOS de demonstração: lotes, empreendimentos assinados e simulações.

Tudo aqui é fictício (nomes, lotes e valores) e gerado com semente fixa. Nada foi
calibrado com dados de nenhuma empresa. A saída segue o mesmo esquema que o app
usa em produção: um banco de lotes (somente leitura) e um banco de configuração
(empreendimentos assinados e simulações).
"""

from __future__ import annotations

from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd

from modelo import (
    carregar_projetos_assinados,
    carregar_simulacoes,
    carregar_todos_lotes,
    criar_esquema_configuracao,
    salvar_projeto_assinado,
    salvar_simulacao,
)

SEMENTE = 42
NOME_BANCO_LOTES = "lotes.db"
NOME_BANCO_CONFIG = "cronograma_config.db"

TIPOS_DE_USO = [
    "Comercial",
    "Residencial",
    "Misto até 6 Pavimentos",
    "Lojas, Escritório, Restaurantes",
    "Hotéis e Torres Corporativas",
    "Escolas e Clínicas",
]

# (nome, lançamento, assinatura, registro, prazo_inicio, obra, prazo_recebimento,
#  meses_vendas, % obra, lotes)
ASSINADOS = [
    ("Projeto Alfa", "2026-03-01", "2025-11-10", "2026-01-20", 0, 40, 6, 10, 0.30, 3),
    ("Projeto Beta", "2026-09-01", "2026-02-15", "2026-06-30", 6, 42, 0, 10, 0.30, 3),
    ("Projeto Gama", "2027-06-01", "2026-10-05", "2027-02-12", 0, 36, 6, 10, 0.30, 3),
    ("Projeto Delta", "2028-02-01", None, None, 6, 30, 6, 10, 0.40, 2),
    ("Projeto Épsilon", "2030-01-01", None, None, 0, 50, 0, 10, 0.30, 3),
    ("Projeto Zeta", "2031-07-01", None, None, 6, 42, 6, 10, 0.30, 2),
]

# Simulações de novos lançamentos (nome, lançamento, lotes)
SIMULACOES = [
    ("Lançamento Hipotético 1", "2029-03-01", 3),
    ("Lançamento Hipotético 2", "2033-01-01", 3),
]


def criar_banco_lotes(caminho: Path, semente: int = SEMENTE) -> pd.DataFrame:
    """Cria o banco de lotes sintético e devolve a tabela gerada."""
    rng = np.random.default_rng(semente)
    quadras = list("ABCDEFGH")
    registros: list[dict] = []

    def novo_lote(status: str, vgv: float, grupo: str = "") -> None:
        numero = len(registros) + 1
        quadra = quadras[(numero - 1) % len(quadras)]
        registros.append(
            {
                "id": numero,
                "lotes": f"Quadra {quadra} · Lote {numero:02d}",
                "empreendimento": grupo,
                "permuta": str(rng.choice(["Não", "Não", "Não", "Parcial", "Sim"])),
                "status": status,
                "analise_mercado": str(rng.choice(TIPOS_DE_USO)),
                "vgv_contrato": round(vgv * rng.uniform(0.9, 1.0), -3) if status == "Assinado" else None,
                "vgv_esperado": round(vgv, -3),
            }
        )

    quantidade_assinados = sum(item[-1] for item in ASSINADOS)
    for nome, *_, quantidade in ASSINADOS:
        for _ in range(quantidade):
            novo_lote("Assinado", float(rng.uniform(4, 16) * 1e6), nome)
    for _ in range(30):
        novo_lote("Disponível", float(min(rng.lognormal(1.9, 0.75), 42.0) * 1e6))
    for _ in range(14):
        novo_lote("Bloqueado", 0.0)
    for _ in range(4):
        novo_lote("Em negociação", float(rng.uniform(2, 12) * 1e6))
    for _ in range(3):
        novo_lote("Disputa Jud.", float(rng.uniform(5, 30) * 1e6))
    assert len(registros) >= quantidade_assinados

    tabela = pd.DataFrame(registros)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if caminho.exists():
        caminho.unlink()
    with sqlite3.connect(caminho) as conexao:
        conexao.execute(
            """
            CREATE TABLE empreendimentos (
                id INTEGER PRIMARY KEY,
                lotes TEXT,
                empreendimento TEXT,
                permuta TEXT,
                status TEXT,
                analise_mercado TEXT,
                vgv_contrato NUMERIC,
                vgv_esperado NUMERIC
            )
            """
        )
        tabela.to_sql("empreendimentos", conexao, if_exists="append", index=False)
    return tabela


def criar_configuracao_inicial(caminho_config: Path, caminho_lotes: Path) -> None:
    """Cadastra os empreendimentos assinados e as simulações de exemplo."""
    if caminho_config.exists():
        caminho_config.unlink()
    criar_esquema_configuracao(caminho_config)
    lotes = carregar_todos_lotes(caminho_lotes)
    assinados_ids = lotes[lotes["status"] == "Assinado"].sort_values("id")["id"].tolist()
    disponiveis_ids = lotes[
        (lotes["status"] == "Disponível") & (lotes["vgv_esperado"] > 0)
    ].sort_values("id")["id"].tolist()

    cursor = 0
    for nome, lancamento, assinatura, registro, p_inicio, obra, p_receb, vendas, pct_obra, qtd in ASSINADOS:
        ids = assinados_ids[cursor:cursor + qtd]
        cursor += qtd
        salvar_projeto_assinado(
            {
                "nome": nome,
                "data_assinatura_contrato": assinatura,
                "data_registro_incorporacao": registro,
                "data_lancamento": lancamento,
                "lotes_ids": ids,
                "prazo_inicio": p_inicio,
                "duracao_obra": obra,
                "prazo_recebimento": p_receb,
                "meses_vendas": vendas,
                "percentual_obra": pct_obra,
                "percentual_final": round(1 - pct_obra, 10),
            },
            lotes,
            carregar_projetos_assinados(caminho_config),
            caminho_config,
            simulacoes_salvas=carregar_simulacoes(caminho_config),
        )

    cursor = 0
    for nome, lancamento, qtd in SIMULACOES:
        ids = disponiveis_ids[cursor:cursor + qtd]
        cursor += qtd
        salvar_simulacao(
            {"nome": nome, "data_lancamento": lancamento, "lotes_ids": ids},
            lotes[lotes["id"].isin(disponiveis_ids)],
            carregar_simulacoes(caminho_config),
            caminho_config,
            empreendimentos_assinados=carregar_projetos_assinados(caminho_config),
        )


def preparar_demo(pasta: Path) -> tuple[Path, Path]:
    """Gera os dois bancos sintéticos dentro de `pasta` e devolve seus caminhos."""
    pasta.mkdir(parents=True, exist_ok=True)
    caminho_lotes = pasta / NOME_BANCO_LOTES
    caminho_config = pasta / NOME_BANCO_CONFIG
    criar_banco_lotes(caminho_lotes)
    criar_configuracao_inicial(caminho_config, caminho_lotes)
    return caminho_lotes, caminho_config
