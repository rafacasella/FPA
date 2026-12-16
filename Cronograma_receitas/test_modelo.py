import json
import sqlite3

import pandas as pd
import pytest

from demo_data import ASSINADOS, SIMULACOES, criar_banco_lotes, preparar_demo
from modelo import (
    ANO_FINAL,
    ANO_INICIAL,
    MESES_TEXTO,
    atualizar_projeto_assinado,
    atualizar_simulacao,
    calcular_ano_final_recebimentos,
    calcular_intervalos_sem_receita,
    carregar_projetos_assinados,
    carregar_simulacoes,
    carregar_todos_lotes,
    consolidar_cronograma,
    contar_anos_abaixo_da_meta,
    excluir_projeto_assinado,
    excluir_simulacao,
    projetar_simulacao,
    projetar_simulacoes,
    salvar_projeto_assinado,
    salvar_simulacao,
)


def test_horizonte_comeca_em_janeiro_de_2026():
    assert ANO_INICIAL == 2026
    assert MESES_TEXTO[0] == "2026-01"


def test_ano_final_acompanha_o_ultimo_recebimento_projetado():
    recebimentos_assinados = pd.DataFrame(
        {
            "mes": pd.period_range("2026-01", periods=30, freq="M"),
            "recebimento": [0.0] * 29 + [100_000.0],
        }
    )
    recebimentos_simulados = pd.DataFrame(
        {
            "mes": pd.period_range("2026-01", periods=54, freq="M"),
            "recebimento": [0.0] * 53 + [200_000.0],
        }
    )

    assert (
        calcular_ano_final_recebimentos(
            recebimentos_assinados,
            recebimentos_simulados,
        )
        == 2030
    )


def test_ano_final_sem_recebimentos_mantem_horizonte_completo():
    vazio = pd.DataFrame(columns=["mes", "recebimento"])
    meses_sem_projetos = pd.DataFrame({"mes": pd.period_range("2026-01", periods=2)})

    assert calcular_ano_final_recebimentos(vazio, meses_sem_projetos) == ANO_FINAL


def test_esquema_adiciona_datas_a_bancos_existentes_sem_perder_registros(tmp_path):
    caminho = tmp_path / "config.db"
    with sqlite3.connect(caminho) as conexao:
        conexao.executescript(
            """
            CREATE TABLE simulacao (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                data_lancamento TEXT NOT NULL,
                lotes_ids TEXT NOT NULL,
                prazo_inicio INTEGER NOT NULL,
                duracao_obra INTEGER NOT NULL,
                prazo_recebimento INTEGER NOT NULL,
                meses_vendas INTEGER NOT NULL,
                percentual_obra REAL NOT NULL,
                percentual_final REAL NOT NULL
            );
            CREATE TABLE empreendimento_assinado (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                data_lancamento TEXT NOT NULL,
                lotes_ids TEXT NOT NULL,
                prazo_inicio INTEGER NOT NULL,
                duracao_obra INTEGER NOT NULL,
                prazo_recebimento INTEGER NOT NULL,
                meses_vendas INTEGER NOT NULL,
                percentual_obra REAL NOT NULL,
                percentual_final REAL NOT NULL
            );
            INSERT INTO simulacao VALUES
                (1, 'Simulação antiga', '2027-01-01', '[1]', 6, 30, 6, 10, 0.3, 0.7);
            INSERT INTO empreendimento_assinado VALUES
                (1, 'Assinado antigo', '2027-01-01', '[2]', 6, 30, 6, 10, 0.3, 0.7);
            """
        )

    simulacoes = carregar_simulacoes(caminho)
    assinados = carregar_projetos_assinados(caminho)

    assert simulacoes.loc[0, "nome"] == "Simulação antiga"
    assert pd.isna(simulacoes.loc[0, "data_assinatura_contrato"])
    assert pd.isna(simulacoes.loc[0, "data_registro_incorporacao"])
    assert assinados.loc[0, "nome"] == "Assinado antigo"
    assert pd.isna(assinados.loc[0, "data_assinatura_contrato"])
    assert pd.isna(assinados.loc[0, "data_registro_incorporacao"])


def test_projecao_distribui_30_porcento_na_obra_e_70_no_final():
    projecao = projetar_simulacao(
        valor_total=1_000_000,
        data_lancamento="2027-01-15",
        prazo_inicio=6,
        duracao_obra=30,
        prazo_recebimento=6,
        meses_vendas=10,
    )
    valores = projecao.set_index("mes")["recebimento"]

    assert valores.loc[pd.Period("2027-06", freq="M")] == 0
    assert valores.loc[pd.Period("2027-07", freq="M")] > 0
    total_durante_obra = valores.loc["2027-07":"2029-12"].sum()
    assert total_durante_obra == pytest.approx(300_000, abs=0.01)
    assert valores.loc[pd.Period("2030-06", freq="M")] == 700_000
    assert valores.sum() == pytest.approx(1_000_000, abs=0.01)


def test_empreendimento_assinado_pode_ser_criado_editado_e_excluido(tmp_path):
    caminho = tmp_path / "config.db"
    lotes = pd.DataFrame(
        {
            "id": [10, 11],
            "lotes": ["Lote Assinado A", "Lote Assinado B"],
            "empreendimento": ["Projeto", "Projeto"],
            "vgv_esperado": [100_000.0, 200_000.0],
        }
    )
    salvos = carregar_projetos_assinados(caminho)
    dados = {
        "nome": "Projeto Assinado",
        "data_assinatura_contrato": "2026-03-10",
        "data_registro_incorporacao": "2026-10-25",
        "data_lancamento": "2027-01-15",
        "lotes_ids": [10],
        "prazo_inicio": 6,
        "duracao_obra": 30,
        "prazo_recebimento": 6,
        "meses_vendas": 10,
    }

    projeto_id = salvar_projeto_assinado(dados, lotes, salvos, caminho)
    salvos = carregar_projetos_assinados(caminho)
    projeto = salvos.iloc[0]
    assert int(projeto["id"]) == projeto_id
    assert json.loads(projeto["lotes_ids"]) == [10]
    assert projeto["data_assinatura_contrato"] == "2026-03-10"
    assert projeto["data_registro_incorporacao"] == "2026-10-25"
    _, mensal = projetar_simulacoes(salvos, lotes)
    assert mensal["simulados"].sum() == pytest.approx(100_000, abs=0.01)

    with pytest.raises(ValueError, match="já estão vinculados"):
        salvar_simulacao(
            {
                **dados,
                "nome": "Simulação com lote já assinado",
            },
            lotes,
            pd.DataFrame(
                columns=[
                    "id",
                    "nome",
                    "data_lancamento",
                    "lotes_ids",
                    "prazo_inicio",
                    "duracao_obra",
                    "prazo_recebimento",
                    "meses_vendas",
                    "percentual_obra",
                    "percentual_final",
                ]
            ),
            caminho,
            empreendimentos_assinados=salvos,
        )

    atualizar_projeto_assinado(
        projeto_id,
        {
            **dados,
            "nome": "Projeto Assinado Revisado",
            "data_assinatura_contrato": "2026-04-15",
            "data_registro_incorporacao": "2026-11-02",
            "lotes_ids": [10, 11],
            "prazo_inicio": 8,
        },
        lotes,
        salvos,
        caminho,
    )
    atualizado = carregar_projetos_assinados(caminho).iloc[0]
    assert atualizado["nome"] == "Projeto Assinado Revisado"
    assert atualizado["data_assinatura_contrato"] == "2026-04-15"
    assert atualizado["data_registro_incorporacao"] == "2026-11-02"
    assert json.loads(atualizado["lotes_ids"]) == [10, 11]
    assert int(atualizado["prazo_inicio"]) == 8

    excluir_projeto_assinado(projeto_id, caminho)
    assert carregar_projetos_assinados(caminho).empty


def test_simulacao_salva_lotes_e_impede_reutilizacao(tmp_path):
    caminho = tmp_path / "config.db"
    lotes = pd.DataFrame(
        {
            "id": [1, 2],
            "lotes": ["Lote A", "Lote B"],
            "empreendimento": ["", ""],
            "vgv_esperado": [100_000.0, 200_000.0],
        }
    )
    simulacoes = pd.DataFrame(
        columns=[
            "id",
            "nome",
            "data_lancamento",
            "lotes_ids",
            "prazo_inicio",
            "duracao_obra",
            "prazo_recebimento",
            "meses_vendas",
            "percentual_obra",
            "percentual_final",
        ]
    )
    nova = {
        "nome": "Projeto Teste",
        "data_assinatura_contrato": "2026-02-01",
        "data_registro_incorporacao": "2026-05-10",
        "data_lancamento": "2026-01-01",
        "lotes_ids": [1],
    }

    salvar_simulacao(nova, lotes, simulacoes, caminho)
    salvas = carregar_simulacoes(caminho)

    assert json.loads(salvas.iloc[0]["lotes_ids"]) == [1]
    assert salvas.iloc[0]["data_lancamento"] == "2026-01-01"
    assert salvas.iloc[0]["data_assinatura_contrato"] == "2026-02-01"
    assert salvas.iloc[0]["data_registro_incorporacao"] == "2026-05-10"
    _, mensal = projetar_simulacoes(salvas, lotes)
    assert mensal["simulados"].sum() == pytest.approx(100_000, abs=0.01)
    with pytest.raises(ValueError, match="não está mais na base"):
        salvar_simulacao(
            {**nova, "nome": "Outro nome"},
            lotes.iloc[[1]],
            salvas,
            caminho,
        )


def test_simulacao_pode_ser_editada_sem_liberar_lotes_de_outras(tmp_path):
    caminho = tmp_path / "config.db"
    lotes = pd.DataFrame(
        {
            "id": [1, 2, 3],
            "lotes": ["Lote A", "Lote B", "Lote C"],
            "empreendimento": ["", "", ""],
            "vgv_esperado": [100_000.0, 200_000.0, 300_000.0],
        }
    )
    simulacoes_vazias = pd.DataFrame(
        columns=[
            "id",
            "nome",
            "data_lancamento",
            "lotes_ids",
            "prazo_inicio",
            "duracao_obra",
            "prazo_recebimento",
            "meses_vendas",
            "percentual_obra",
            "percentual_final",
        ]
    )
    id_primeira = salvar_simulacao(
        {
            "nome": "Projeto A",
            "data_assinatura_contrato": "2026-03-01",
            "data_registro_incorporacao": "2026-08-01",
            "data_lancamento": "2027-01-01",
            "lotes_ids": [1],
        },
        lotes,
        simulacoes_vazias,
        caminho,
    )
    apos_primeira = carregar_simulacoes(caminho)
    id_segunda = salvar_simulacao(
        {
            "nome": "Projeto B",
            "data_lancamento": "2028-01-01",
            "lotes_ids": [2],
        },
        lotes,
        apos_primeira,
        caminho,
    )
    simulacoes_salvas = carregar_simulacoes(caminho)

    atualizar_simulacao(
        id_primeira,
        {
            "nome": "Projeto A — revisado",
            "data_assinatura_contrato": "2026-04-01",
            "data_registro_incorporacao": "2026-09-01",
            "data_lancamento": "2027-03-01",
            "lotes_ids": [1, 3],
            "prazo_inicio": 8,
            "duracao_obra": 36,
            "prazo_recebimento": 4,
            "meses_vendas": 10,
        },
        lotes[lotes["id"].isin([1, 3])],
        simulacoes_salvas,
        caminho,
    )
    atualizadas = carregar_simulacoes(caminho)
    atualizada = atualizadas.loc[atualizadas["id"] == id_primeira].iloc[0]

    assert atualizada["nome"] == "Projeto A — revisado"
    assert atualizada["data_lancamento"] == "2027-03-01"
    assert atualizada["data_assinatura_contrato"] == "2026-04-01"
    assert atualizada["data_registro_incorporacao"] == "2026-09-01"
    assert json.loads(atualizada["lotes_ids"]) == [1, 3]
    assert int(atualizada["prazo_inicio"]) == 8
    with pytest.raises(ValueError, match="já estão vinculados"):
        atualizar_simulacao(
            id_primeira,
            {
                "nome": "Projeto A",
                "data_lancamento": "2027-01-01",
                "lotes_ids": [2],
            },
            lotes,
            atualizadas,
            caminho,
        )

    excluir_simulacao(id_segunda, caminho)
    apos_exclusao = carregar_simulacoes(caminho)
    assert set(apos_exclusao["nome"]) == {"Projeto A — revisado"}


def test_intervalos_sem_receita_contam_meses_consecutivos():
    cronograma = pd.DataFrame(
        {
            "mes": pd.period_range("2027-01", periods=5, freq="M"),
            "consolidado": [10, 0, 0, 0, 15],
        }
    )

    intervalos = calcular_intervalos_sem_receita(cronograma)

    assert intervalos.to_dict("records") == [
        {
            "inicio": pd.Period("2027-02", freq="M"),
            "fim": pd.Period("2027-04", freq="M"),
            "meses": 3,
        }
    ]


def test_conta_anos_abaixo_da_meta_no_intervalo_selecionado():
    recebimentos_anuais = pd.DataFrame(
        {
            "ano": [2026, 2027, 2028, 2029],
            "consolidado": [0.0, 5_000_000.0, 10_000_000.0, 30_000_000.0],
        }
    )

    assert contar_anos_abaixo_da_meta(
        recebimentos_anuais,
        ano_inicio=2027,
        ano_fim=2029,
        meta_anual=10_000_000,
    ) == 1


# --- testes específicos da versão com dados sintéticos -----------------------


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("demo")
    caminho_lotes, caminho_config = preparar_demo(pasta)
    return {
        "lotes": carregar_todos_lotes(caminho_lotes),
        "simulacoes": carregar_simulacoes(caminho_config),
        "assinados": carregar_projetos_assinados(caminho_config),
    }


def test_lotes_sinteticos_cobrem_todos_os_status_e_vgv_zero(demo):
    lotes = demo["lotes"]
    assert lotes["id"].is_unique
    assert set(lotes["status"]) >= {"Assinado", "Disponível", "Bloqueado"}
    assert (lotes["vgv_esperado"] == 0).any()
    assert (lotes["vgv_esperado"] >= 0).all()


def test_lotes_sinteticos_sao_reprodutiveis(tmp_path):
    primeira = criar_banco_lotes(tmp_path / "a.db")
    segunda = criar_banco_lotes(tmp_path / "b.db")
    pd.testing.assert_frame_equal(primeira, segunda)


def test_demo_cadastra_assinados_e_simulacoes_sem_reutilizar_lotes(demo):
    assert len(demo["assinados"]) == len(ASSINADOS)
    assert len(demo["simulacoes"]) == len(SIMULACOES)
    usados = [
        lote
        for tabela in (demo["assinados"], demo["simulacoes"])
        for ids in tabela["lotes_ids"]
        for lote in json.loads(ids)
    ]
    assert len(usados) == len(set(usados))


def test_cronograma_da_demo_conserva_o_vgv_dos_projetos(demo):
    por_assinado, mensal_assinado = projetar_simulacoes(demo["assinados"], demo["lotes"])
    por_simulado, mensal_simulado = projetar_simulacoes(demo["simulacoes"], demo["lotes"])
    esperado_assinado = sum(
        demo["lotes"].loc[demo["lotes"]["id"].isin(json.loads(ids)), "vgv_esperado"].sum()
        for ids in demo["assinados"]["lotes_ids"]
    )
    esperado_simulado = sum(
        demo["lotes"].loc[demo["lotes"]["id"].isin(json.loads(ids)), "vgv_esperado"].sum()
        for ids in demo["simulacoes"]["lotes_ids"]
    )
    assert mensal_assinado["simulados"].sum() == pytest.approx(esperado_assinado, abs=0.05)
    assert mensal_simulado["simulados"].sum() == pytest.approx(esperado_simulado, abs=0.05)

    cronograma = consolidar_cronograma(
        por_assinado.rename(columns={"nome": "projeto", "recebimento": "valor"})[
            ["mes", "projeto", "valor"]
        ],
        mensal_simulado,
    )
    assert cronograma["consolidado"].sum() == pytest.approx(
        esperado_assinado + esperado_simulado, abs=0.1
    )
    assert cronograma["ano"].min() == ANO_INICIAL
    assert cronograma["ano"].max() == ANO_FINAL


@pytest.mark.parametrize("pct_obra", [0.0, 0.3, 0.5, 1.0])
def test_percentuais_da_obra_e_do_final_sempre_somam_o_total(pct_obra):
    projecao = projetar_simulacao(
        valor_total=2_500_000,
        data_lancamento="2028-04-10",
        prazo_inicio=6,
        duracao_obra=30,
        prazo_recebimento=6,
        meses_vendas=10,
        percentual_obra=pct_obra,
        percentual_final=1 - pct_obra,
    )
    valores = projecao.set_index("mes")["recebimento"]
    fim_obra = pd.Period("2028-04", freq="M") + 6 + 30 - 1
    assert valores.loc[: fim_obra].sum() == pytest.approx(2_500_000 * pct_obra, abs=0.05)
    assert valores.sum() == pytest.approx(2_500_000, abs=0.05)
