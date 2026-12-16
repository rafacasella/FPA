"""Data access and monthly revenue projection for the revenue schedule demo (synthetic data)."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import sqlite3
from typing import Any

import numpy as np
import pandas as pd

ANO_INICIAL = 2026
ANO_FINAL = 2050
MESES = pd.period_range(
    f"{ANO_INICIAL}-01",
    f"{ANO_FINAL}-12",
    freq="M",
)
MESES_TEXTO = tuple(str(mes) for mes in MESES)


def calcular_ano_final_recebimentos(*projecoes: pd.DataFrame) -> int:
    """Return the year of the last positive projected receipt."""
    meses_com_recebimentos: list[pd.Period] = []
    for projecao in projecoes:
        if projecao.empty or (
            "recebimento" not in projecao.columns
            and "nome" not in projecao.columns
        ):
            continue
        if not {"mes", "recebimento"}.issubset(projecao.columns):
            raise ValueError(
                "A projeção precisa conter mês e valor de recebimento."
            )
        meses_com_recebimentos.extend(
            projecao.loc[projecao["recebimento"] > 0, "mes"].tolist()
        )
    if not meses_com_recebimentos:
        return ANO_FINAL
    return max(meses_com_recebimentos).year


def contar_anos_abaixo_da_meta(
    recebimentos_anuais: pd.DataFrame,
    ano_inicio: int,
    ano_fim: int,
    meta_anual: float,
) -> int:
    anos_periodo = recebimentos_anuais[
        recebimentos_anuais["ano"].between(ano_inicio, ano_fim)
    ]
    return int((anos_periodo["consolidado"] < meta_anual).sum())


def _conectar_somente_leitura(caminho: Path) -> sqlite3.Connection:
    if not caminho.is_file():
        raise FileNotFoundError(f"Não encontrei o banco de lotes: {caminho}")
    return sqlite3.connect(f"file:{caminho.resolve()}?mode=ro", uri=True)




def carregar_todos_lotes(
    caminho: Path,
) -> pd.DataFrame:
    """Load every lot from the source database, regardless of its status."""
    with _conectar_somente_leitura(caminho) as conexao:
        lotes = pd.read_sql_query(
            """
            SELECT id, lotes, empreendimento, status, vgv_esperado
            FROM empreendimentos
            """,
            conexao,
        )
    lotes["vgv_esperado"] = pd.to_numeric(
        lotes["vgv_esperado"],
        errors="coerce",
    ).fillna(0.0)
    if lotes["id"].duplicated().any():
        raise ValueError("O banco contém IDs de lotes duplicados.")
    return lotes.sort_values(["empreendimento", "lotes", "id"]).reset_index(
        drop=True
    )


def criar_meses() -> pd.PeriodIndex:
    return MESES.copy()


def criar_esquema_configuracao(
    caminho: Path,
) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(caminho) as conexao:
        conexao.executescript(
            """
            CREATE TABLE IF NOT EXISTS simulacao (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                data_assinatura_contrato TEXT,
                data_registro_incorporacao TEXT,
                data_lancamento TEXT NOT NULL,
                lotes_ids TEXT NOT NULL,
                prazo_inicio INTEGER NOT NULL CHECK (prazo_inicio >= 0),
                duracao_obra INTEGER NOT NULL CHECK (duracao_obra > 0),
                prazo_recebimento INTEGER NOT NULL CHECK (prazo_recebimento >= 0),
                meses_vendas INTEGER NOT NULL CHECK (meses_vendas > 0),
                percentual_obra REAL NOT NULL CHECK (percentual_obra BETWEEN 0 AND 1),
                percentual_final REAL NOT NULL CHECK (percentual_final BETWEEN 0 AND 1)
            );
            CREATE TABLE IF NOT EXISTS empreendimento_assinado (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                data_assinatura_contrato TEXT,
                data_registro_incorporacao TEXT,
                data_lancamento TEXT NOT NULL,
                lotes_ids TEXT NOT NULL,
                prazo_inicio INTEGER NOT NULL CHECK (prazo_inicio >= 0),
                duracao_obra INTEGER NOT NULL CHECK (duracao_obra > 0),
                prazo_recebimento INTEGER NOT NULL CHECK (prazo_recebimento >= 0),
                meses_vendas INTEGER NOT NULL CHECK (meses_vendas > 0),
                percentual_obra REAL NOT NULL CHECK (percentual_obra BETWEEN 0 AND 1),
                percentual_final REAL NOT NULL CHECK (percentual_final BETWEEN 0 AND 1)
            );
            """
        )
        for tabela in ("simulacao", "empreendimento_assinado"):
            colunas = {
                linha[1]
                for linha in conexao.execute(f"PRAGMA table_info({tabela})")
            }
            for coluna in (
                "data_assinatura_contrato",
                "data_registro_incorporacao",
            ):
                if coluna not in colunas:
                    conexao.execute(
                        f"ALTER TABLE {tabela} ADD COLUMN {coluna} TEXT"
                    )




def carregar_simulacoes(
    caminho: Path,
) -> pd.DataFrame:
    """Load the saved simulated launches."""
    criar_esquema_configuracao(caminho)
    with sqlite3.connect(caminho) as conexao:
        return pd.read_sql_query(
            """
            SELECT id, nome, data_assinatura_contrato,
                   data_registro_incorporacao, data_lancamento, lotes_ids,
                   prazo_inicio,
                   duracao_obra, prazo_recebimento, meses_vendas,
                   percentual_obra, percentual_final
            FROM simulacao
            ORDER BY id
            """,
            conexao,
        )


def carregar_projetos_assinados(
    caminho: Path,
) -> pd.DataFrame:
    criar_esquema_configuracao(caminho)
    with sqlite3.connect(caminho) as conexao:
        return pd.read_sql_query(
            """
            SELECT id, nome, data_assinatura_contrato,
                   data_registro_incorporacao, data_lancamento, lotes_ids,
                   prazo_inicio,
                   duracao_obra, prazo_recebimento, meses_vendas,
                   percentual_obra, percentual_final
            FROM empreendimento_assinado
            ORDER BY id
            """,
            conexao,
        )




def validar_simulacao(
    simulacao: dict[str, Any],
    lotes_disponiveis: pd.DataFrame,
    simulacoes_salvas: pd.DataFrame | None = None,
    simulacao_id_atual: int | None = None,
    contexto: str = "simulação",
    empreendimentos_adicionais: pd.DataFrame | None = None,
) -> list[int]:
    nome = str(simulacao.get("nome", "")).strip()
    if not nome:
        if contexto == "simulação":
            raise ValueError("Informe o nome do empreendimento simulado.")
        raise ValueError(f"Informe o nome do empreendimento ({contexto}).")
    try:
        data_lancamento = pd.Timestamp(simulacao["data_lancamento"]).to_period("M")
    except (KeyError, TypeError, ValueError) as erro:
        raise ValueError("Informe uma data de lançamento válida.") from erro
    if data_lancamento < MESES[0] or data_lancamento > MESES[-1]:
        raise ValueError(
            f"A data de lançamento deve estar entre "
            f"{ANO_INICIAL} e {ANO_FINAL}."
        )

    lotes_ids = [int(valor) for valor in simulacao.get("lotes_ids", [])]
    ids_validos = set(lotes_disponiveis["id"].astype(int))
    if not lotes_ids or len(lotes_ids) != len(set(lotes_ids)):
        if contexto == "simulação":
            raise ValueError("Selecione ao menos um lote, sem duplicatas.")
        raise ValueError(
            f"Selecione ao menos um lote para o empreendimento ({contexto}), "
            "sem duplicatas."
        )
    if not set(lotes_ids).issubset(ids_validos):
        if contexto == "simulação":
            raise ValueError("A seleção inclui lote que não está mais na base.")
        raise ValueError(
            f"A seleção inclui lote que não está mais válido para o "
            f"empreendimento ({contexto})."
        )

    prazo_inicio = int(simulacao.get("prazo_inicio", 6))
    duracao_obra = int(simulacao.get("duracao_obra", 30))
    prazo_recebimento = int(simulacao.get("prazo_recebimento", 6))
    meses_vendas = int(simulacao.get("meses_vendas", 10))
    percentual_obra = float(simulacao.get("percentual_obra", 0.3))
    percentual_final = float(simulacao.get("percentual_final", 0.7))
    if prazo_inicio < 0 or duracao_obra <= 0 or prazo_recebimento < 0:
        raise ValueError("Os prazos devem ser válidos e a obra deve durar meses.")
    if meses_vendas <= 0 or meses_vendas > duracao_obra + prazo_inicio:
        raise ValueError(
            "A curva de vendas deve terminar até o final da obra."
        )
    if (
        not np.isfinite(percentual_obra)
        or not np.isfinite(percentual_final)
        or percentual_obra < 0
        or percentual_final < 0
        or not np.isclose(percentual_obra + percentual_final, 1.0)
    ):
        raise ValueError("Os percentuais durante e após a obra devem somar 100%.")
    if simulacoes_salvas is not None:
        outras_simulacoes = simulacoes_salvas
        if simulacao_id_atual is not None:
            outras_simulacoes = outras_simulacoes[
                outras_simulacoes["id"].astype(int) != int(simulacao_id_atual)
            ]
    else:
        outras_simulacoes = pd.DataFrame(columns=["nome", "lotes_ids"])

    outros_registros = [outras_simulacoes]
    if empreendimentos_adicionais is not None:
        outros_registros.append(empreendimentos_adicionais)
    registros_existentes = pd.concat(outros_registros, ignore_index=True)
    if not registros_existentes.empty:
        iguais = registros_existentes[
            registros_existentes["nome"].str.casefold() == nome.casefold()
        ]
        if not iguais.empty:
            if contexto == "simulação":
                raise ValueError(f"Já existe uma simulação chamada '{nome}'.")
            raise ValueError(
                f"Já existe um empreendimento ({contexto}) chamado '{nome}'."
            )
        lotes_em_uso = {
            int(lote_id)
            for ids_json in registros_existentes["lotes_ids"]
            for lote_id in json.loads(ids_json)
        }
        if lotes_em_uso.intersection(lotes_ids):
            raise ValueError(
                "Um ou mais lotes já estão vinculados a outro empreendimento."
            )
    return lotes_ids


def _valores_simulacao(
    simulacao: dict[str, Any],
    lotes_ids: list[int],
) -> tuple[Any, ...]:
    data_lancamento = pd.Timestamp(simulacao["data_lancamento"])

    def formatar_data_opcional(chave: str) -> str | None:
        valor = simulacao.get(chave)
        if valor is None or (isinstance(valor, str) and not valor.strip()):
            return None
        try:
            data = pd.Timestamp(valor)
        except (TypeError, ValueError) as erro:
            raise ValueError(f"A data informada em {chave} é inválida.") from erro
        if pd.isna(data):
            return None
        return data.date().isoformat()

    return (
        str(simulacao["nome"]).strip(),
        formatar_data_opcional("data_assinatura_contrato"),
        formatar_data_opcional("data_registro_incorporacao"),
        data_lancamento.date().isoformat(),
        json.dumps(lotes_ids),
        int(simulacao.get("prazo_inicio", 6)),
        int(simulacao.get("duracao_obra", 30)),
        int(simulacao.get("prazo_recebimento", 6)),
        int(simulacao.get("meses_vendas", 10)),
        float(simulacao.get("percentual_obra", 0.3)),
        float(simulacao.get("percentual_final", 0.7)),
    )


def salvar_simulacao(
    simulacao: dict[str, Any],
    lotes_disponiveis: pd.DataFrame,
    simulacoes_salvas: pd.DataFrame,
    caminho: Path,
    empreendimentos_assinados: pd.DataFrame | None = None,
) -> int:
    lotes_ids = validar_simulacao(
        simulacao,
        lotes_disponiveis,
        simulacoes_salvas,
        empreendimentos_adicionais=empreendimentos_assinados,
    )
    selecionados = lotes_disponiveis[
        lotes_disponiveis["id"].isin(lotes_ids)
    ]
    vgv = float(selecionados["vgv_esperado"].sum())
    if not np.isfinite(vgv) or vgv <= 0:
        raise ValueError("Os lotes selecionados precisam ter VGV positivo.")
    criar_esquema_configuracao(caminho)
    with sqlite3.connect(caminho) as conexao:
        cursor = conexao.execute(
            """
            INSERT INTO simulacao (
                nome, data_assinatura_contrato, data_registro_incorporacao,
                data_lancamento, lotes_ids, prazo_inicio, duracao_obra,
                prazo_recebimento, meses_vendas, percentual_obra, percentual_final
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            _valores_simulacao(simulacao, lotes_ids),
        )
        return int(cursor.lastrowid)


def atualizar_simulacao(
    simulacao_id: int,
    simulacao: dict[str, Any],
    lotes_disponiveis: pd.DataFrame,
    simulacoes_salvas: pd.DataFrame,
    caminho: Path,
    empreendimentos_assinados: pd.DataFrame | None = None,
) -> None:
    """Validate and update an existing simulated project."""
    lotes_ids = validar_simulacao(
        simulacao,
        lotes_disponiveis,
        simulacoes_salvas,
        simulacao_id_atual=simulacao_id,
        empreendimentos_adicionais=empreendimentos_assinados,
    )
    selecionados = lotes_disponiveis[
        lotes_disponiveis["id"].astype(int).isin(lotes_ids)
    ]
    vgv = float(selecionados["vgv_esperado"].sum())
    if not np.isfinite(vgv) or vgv <= 0:
        raise ValueError("Os lotes selecionados precisam ter VGV positivo.")

    criar_esquema_configuracao(caminho)
    with sqlite3.connect(caminho) as conexao:
        cursor = conexao.execute(
            """
            UPDATE simulacao
            SET nome = ?, data_assinatura_contrato = ?,
                data_registro_incorporacao = ?, data_lancamento = ?,
                lotes_ids = ?, prazo_inicio = ?, duracao_obra = ?,
                prazo_recebimento = ?, meses_vendas = ?, percentual_obra = ?,
                percentual_final = ?
            WHERE id = ?
            """,
            (*_valores_simulacao(simulacao, lotes_ids), int(simulacao_id)),
        )
        if cursor.rowcount != 1:
            raise ValueError("A simulação selecionada não foi encontrada.")


def salvar_projeto_assinado(
    projeto: dict[str, Any],
    lotes_assinados: pd.DataFrame,
    projetos_salvos: pd.DataFrame,
    caminho: Path,
    simulacoes_salvas: pd.DataFrame | None = None,
) -> int:
    lotes_ids = validar_simulacao(
        projeto,
        lotes_assinados,
        projetos_salvos,
        contexto="empreendimento assinado",
        empreendimentos_adicionais=simulacoes_salvas,
    )
    selecionados = lotes_assinados[
        lotes_assinados["id"].astype(int).isin(lotes_ids)
    ]
    vgv = float(selecionados["vgv_esperado"].sum())
    if not np.isfinite(vgv) or vgv <= 0:
        raise ValueError("Os lotes assinados precisam ter VGV positivo.")

    criar_esquema_configuracao(caminho)
    with sqlite3.connect(caminho) as conexao:
        cursor = conexao.execute(
            """
            INSERT INTO empreendimento_assinado (
                nome, data_assinatura_contrato, data_registro_incorporacao,
                data_lancamento, lotes_ids, prazo_inicio, duracao_obra,
                prazo_recebimento, meses_vendas, percentual_obra, percentual_final
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            _valores_simulacao(projeto, lotes_ids),
        )
        return int(cursor.lastrowid)


def atualizar_projeto_assinado(
    projeto_id: int,
    projeto: dict[str, Any],
    lotes_assinados: pd.DataFrame,
    projetos_salvos: pd.DataFrame,
    caminho: Path,
    simulacoes_salvas: pd.DataFrame | None = None,
) -> None:
    lotes_ids = validar_simulacao(
        projeto,
        lotes_assinados,
        projetos_salvos,
        simulacao_id_atual=projeto_id,
        contexto="empreendimento assinado",
        empreendimentos_adicionais=simulacoes_salvas,
    )
    selecionados = lotes_assinados[
        lotes_assinados["id"].astype(int).isin(lotes_ids)
    ]
    vgv = float(selecionados["vgv_esperado"].sum())
    if not np.isfinite(vgv) or vgv <= 0:
        raise ValueError("Os lotes assinados precisam ter VGV positivo.")

    criar_esquema_configuracao(caminho)
    with sqlite3.connect(caminho) as conexao:
        cursor = conexao.execute(
            """
            UPDATE empreendimento_assinado
            SET nome = ?, data_assinatura_contrato = ?,
                data_registro_incorporacao = ?, data_lancamento = ?,
                lotes_ids = ?, prazo_inicio = ?, duracao_obra = ?,
                prazo_recebimento = ?, meses_vendas = ?, percentual_obra = ?,
                percentual_final = ?
            WHERE id = ?
            """,
            (*_valores_simulacao(projeto, lotes_ids), int(projeto_id)),
        )
        if cursor.rowcount != 1:
            raise ValueError("O empreendimento assinado não foi encontrado.")


def excluir_projeto_assinado(
    projeto_id: int,
    caminho: Path,
) -> None:
    criar_esquema_configuracao(caminho)
    with sqlite3.connect(caminho) as conexao:
        cursor = conexao.execute(
            "DELETE FROM empreendimento_assinado WHERE id = ?",
            (int(projeto_id),),
        )
        if cursor.rowcount != 1:
            raise ValueError("O empreendimento assinado não foi encontrado.")


def excluir_simulacao(
    simulacao_id: int,
    caminho: Path,
) -> None:
    criar_esquema_configuracao(caminho)
    with sqlite3.connect(caminho) as conexao:
        cursor = conexao.execute(
            "DELETE FROM simulacao WHERE id = ?",
            (int(simulacao_id),),
        )
        if cursor.rowcount != 1:
            raise ValueError("A simulação selecionada não foi encontrada.")


def _distribuir_centavos(
    total_centavos: int,
    quantidade_meses: int,
) -> list[int]:
    base, resto = divmod(total_centavos, quantidade_meses)
    return [
        base + (1 if indice < resto else 0)
        for indice in range(quantidade_meses)
    ]


def projetar_simulacao(
    valor_total: float,
    data_lancamento: date | str | pd.Timestamp,
    prazo_inicio: int = 6,
    duracao_obra: int = 30,
    prazo_recebimento: int = 6,
    meses_vendas: int = 10,
    percentual_obra: float = 0.3,
    percentual_final: float = 0.7,
) -> pd.DataFrame:
    """Project one simulated project using sales cohorts and construction receipts."""
    if not np.isfinite(valor_total) or valor_total <= 0:
        raise ValueError("O valor total do empreendimento deve ser positivo.")
    if prazo_inicio < 0 or duracao_obra <= 0 or prazo_recebimento < 0:
        raise ValueError("Os prazos informados são inválidos.")
    if meses_vendas <= 0 or meses_vendas > duracao_obra + prazo_inicio:
        raise ValueError("A curva de vendas deve terminar até o final da obra.")
    if (
        percentual_obra < 0
        or percentual_final < 0
        or not np.isclose(percentual_obra + percentual_final, 1.0)
    ):
        raise ValueError("Os percentuais de recebimento devem somar 100%.")

    lancamento = pd.Timestamp(data_lancamento).to_period("M")
    inicio_obra = lancamento + int(prazo_inicio)
    fim_obra = inicio_obra + int(duracao_obra) - 1
    mes_recebimento_final = fim_obra + int(prazo_recebimento)

    total_centavos = int(round(float(valor_total) * 100))
    total_durante = int(round(total_centavos * percentual_obra))
    total_final = total_centavos - total_durante
    recebimentos_centavos: dict[pd.Period, int] = {}
    vendas_por_mes = _distribuir_centavos(total_centavos, int(meses_vendas))
    recebimentos_obra_por_coorte = _distribuir_centavos(
        total_durante,
        int(meses_vendas),
    )

    for indice, (venda_centavos, recebimento_coorte) in enumerate(
        zip(vendas_por_mes, recebimentos_obra_por_coorte),
        start=0,
    ):
        mes_venda = lancamento + indice
        primeiro_mes_recebimento = max(mes_venda, inicio_obra)
        meses_elegiveis = pd.period_range(
            primeiro_mes_recebimento,
            fim_obra,
            freq="M",
        )
        valores_coorte = _distribuir_centavos(
            recebimento_coorte,
            len(meses_elegiveis),
        )
        for mes, valor in zip(meses_elegiveis, valores_coorte):
            recebimentos_centavos[mes] = (
                recebimentos_centavos.get(mes, 0) + valor
            )

    recebimentos_centavos[mes_recebimento_final] = (
        recebimentos_centavos.get(mes_recebimento_final, 0) + total_final
    )
    valores = [
        recebimentos_centavos.get(mes, 0) / 100
        for mes in MESES
    ]
    return pd.DataFrame(
        {
            "mes": MESES,
            "recebimento": valores,
        }
    )


def projetar_simulacoes(
    simulacoes: pd.DataFrame,
    lotes_disponiveis: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return monthly simulated receipts per scenario and their totals."""
    if simulacoes.empty:
        vazio = pd.DataFrame({"mes": MESES})
        return vazio, pd.DataFrame({"mes": MESES, "simulados": 0.0})

    registros: list[pd.DataFrame] = []
    for _, simulacao in simulacoes.iterrows():
        lotes_ids = [int(valor) for valor in json.loads(simulacao["lotes_ids"])]
        vgv = float(
            lotes_disponiveis.loc[
                lotes_disponiveis["id"].isin(lotes_ids),
                "vgv_esperado",
            ].sum()
        )
        projetado = projetar_simulacao(
            valor_total=vgv,
            data_lancamento=simulacao["data_lancamento"],
            prazo_inicio=int(simulacao["prazo_inicio"]),
            duracao_obra=int(simulacao["duracao_obra"]),
            prazo_recebimento=int(simulacao["prazo_recebimento"]),
            meses_vendas=int(simulacao["meses_vendas"]),
            percentual_obra=float(simulacao["percentual_obra"]),
            percentual_final=float(simulacao["percentual_final"]),
        )
        projetado["nome"] = str(simulacao["nome"])
        projetado["vgv"] = vgv
        registros.append(projetado)

    por_projeto = pd.concat(registros, ignore_index=True)
    agregado = (
        por_projeto.groupby("mes", as_index=False)["recebimento"]
        .sum()
        .rename(columns={"recebimento": "simulados"})
    )
    todos_meses = pd.DataFrame({"mes": MESES})
    agregado = todos_meses.merge(agregado, on="mes", how="left")
    agregado["simulados"] = agregado["simulados"].fillna(0.0)
    return por_projeto, agregado


def consolidar_cronograma(
    recebimentos_reais: pd.DataFrame,
    recebimentos_simulados: pd.DataFrame,
) -> pd.DataFrame:
    reais = (
        recebimentos_reais.groupby("mes", as_index=False)["valor"]
        .sum()
        .rename(columns={"valor": "reais"})
        if not recebimentos_reais.empty
        else pd.DataFrame({"mes": MESES, "reais": 0.0})
    )
    simulados = recebimentos_simulados.rename(
        columns={"simulados": "simulados"}
    )
    cronograma = (
        pd.DataFrame({"mes": MESES})
        .merge(reais, on="mes", how="left")
        .merge(simulados, on="mes", how="left")
        .fillna({"reais": 0.0, "simulados": 0.0})
    )
    cronograma["consolidado"] = cronograma["reais"] + cronograma["simulados"]
    cronograma["ano"] = cronograma["mes"].map(lambda mes: mes.year)
    return cronograma


def calcular_intervalos_sem_receita(
    cronograma: pd.DataFrame,
) -> pd.DataFrame:
    """Find consecutive zero-receipt months across the consolidated schedule."""
    if cronograma.empty:
        return pd.DataFrame(columns=["inicio", "fim", "meses"])
    sem_receita = cronograma.sort_values("mes")["consolidado"].to_numpy() <= 0
    intervalos: list[dict[str, Any]] = []
    inicio: int | None = None
    meses_ordenados = cronograma.sort_values("mes")["mes"].tolist()
    for indice, sem_valor in enumerate(sem_receita):
        if sem_valor and inicio is None:
            inicio = indice
        if inicio is not None and (
            not sem_valor or indice == len(sem_receita) - 1
        ):
            fim_indice = indice - 1 if not sem_valor else indice
            intervalos.append(
                {
                    "inicio": meses_ordenados[inicio],
                    "fim": meses_ordenados[fim_indice],
                    "meses": fim_indice - inicio + 1,
                }
            )
            inicio = None
    return pd.DataFrame(intervalos, columns=["inicio", "fim", "meses"])






def tabela_despesas_simuladas(
    simulacoes: pd.DataFrame,
    lotes_disponiveis: pd.DataFrame,
) -> pd.DataFrame:
    if simulacoes.empty:
        return pd.DataFrame(
            columns=[
                "nome",
                "lotes",
                "valor_total",
                "data_assinatura_contrato",
                "data_registro_incorporacao",
                "data_lancamento",
            ]
        )
    linhas = []
    lotes_por_id = lotes_disponiveis.set_index("id")["lotes"].to_dict()
    for _, simulacao in simulacoes.iterrows():
        lotes_ids = [int(valor) for valor in json.loads(simulacao["lotes_ids"])]
        linhas.append(
            {
                "nome": simulacao["nome"],
                "lotes": ", ".join(
                    str(lotes_por_id.get(lote_id, lote_id))
                    for lote_id in lotes_ids
                ),
                "valor_total": float(
                    lotes_disponiveis.loc[
                        lotes_disponiveis["id"].isin(lotes_ids),
                        "vgv_esperado",
                    ].sum()
                ),
                "data_assinatura_contrato": simulacao.get(
                    "data_assinatura_contrato"
                ),
                "data_registro_incorporacao": simulacao.get(
                    "data_registro_incorporacao"
                ),
                "data_lancamento": simulacao["data_lancamento"],
            }
        )
    return pd.DataFrame(linhas)
