"""Cronograma de Recebimentos e Novos Lançamentos — DEMO com dados sintéticos."""

from datetime import date
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from modelo import (
    ANO_FINAL,
    ANO_INICIAL,
    atualizar_projeto_assinado,
    atualizar_simulacao,
    calcular_intervalos_sem_receita,
    calcular_ano_final_recebimentos,
    contar_anos_abaixo_da_meta,
    carregar_todos_lotes,
    carregar_simulacoes,
    carregar_projetos_assinados,
    consolidar_cronograma,
    excluir_projeto_assinado,
    excluir_simulacao,
    projetar_simulacoes,
    salvar_projeto_assinado,
    salvar_simulacao,
    tabela_despesas_simuladas,
)
from demo_data import preparar_demo

COR_REAL = "#3FA66A"
COR_SIMULADO = "#A8D672"
COR_DESTAQUE_META = "#FF4B4B"
CHAVE_META_ANUAL = "meta_anual_recebimentos_milhoes"
CHAVE_META_ANUAL_ALTERADA = "meta_anual_recebimentos_alterada"

st.set_page_config(
    page_title="Cronograma de Recebimentos",
    page_icon="📈",
    layout="wide",
)


def obter_caminhos_da_sessao() -> tuple[Path, Path]:
    """Dados sintéticos isolados por visitante (edições não vazam para outros)."""
    pasta = st.session_state.get("pasta_demo")
    if pasta is None or not Path(pasta).is_dir():
        pasta = tempfile.mkdtemp(prefix="cronograma_demo_")
        preparar_demo(Path(pasta))
        st.session_state["pasta_demo"] = pasta
    return Path(pasta) / "lotes.db", Path(pasta) / "cronograma_config.db"


def restaurar_demo() -> None:
    pasta = st.session_state.pop("pasta_demo", None)
    if pasta:
        shutil.rmtree(pasta, ignore_errors=True)
    for chave in list(st.session_state.keys()):
        if chave != "pasta_demo":
            del st.session_state[chave]


def formatar_moeda(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def formatar_data(valor: object) -> str:
    if valor is None or pd.isna(valor):
        return "—"
    return pd.Timestamp(valor).strftime("%d/%m/%Y")


def registrar_alteracao_meta_anual() -> None:
    st.session_state[CHAVE_META_ANUAL_ALTERADA] = True


st.title("Cronograma de Recebimentos")
st.caption(
    "Visão executiva dos empreendimentos já assinados e/ou iniciados e a simulação para apoiar o "
    "planejamento de novos lançamentos."
)
st.info(
    "Demonstração com **dados sintéticos** (empreendimentos, lotes e valores fictícios). "
    "Metodologia e código são reais; os números de negócio são simulados. "
    "Suas edições valem só para esta sessão."
)
with st.sidebar:
    st.header("Demonstração")
    st.caption("Você pode adicionar, editar e excluir empreendimentos e simulações.")
    if st.button("Restaurar dados de demonstração"):
        restaurar_demo()
        st.rerun()

CAMINHO_BASE, CAMINHO_CONFIG = obter_caminhos_da_sessao()

try:
    todos_lotes = carregar_todos_lotes(CAMINHO_BASE)
    simulacoes = carregar_simulacoes(CAMINHO_CONFIG)
    projetos_assinados = carregar_projetos_assinados(CAMINHO_CONFIG)
except (FileNotFoundError, OSError, sqlite3.Error, ValueError) as erro:
    st.error(f"Não foi possível carregar a base do cronograma: {erro}")
    st.stop()

for chave, mensagem in (
    ("projeto_assinado_salvo", "Empreendimento assinado salvo."),
    ("projeto_assinado_atualizado", "Empreendimento assinado atualizado."),
    ("projeto_assinado_excluido", "Empreendimento assinado excluído."),
    ("simulacao_salva", "Simulação salva."),
    ("simulacao_atualizada", "Alterações da simulação salvas."),
    ("simulacao_excluida", "Simulação excluída."),
):
    if st.session_state.pop(chave, False):
        st.success(mensagem)

id_assinado_em_edicao = st.session_state.get("projeto_assinado_em_edicao")
ids_projetos_assinados = (
    set(projetos_assinados["id"].astype(int))
    if not projetos_assinados.empty
    else set()
)
if (
    id_assinado_em_edicao is not None
    and int(id_assinado_em_edicao) not in ids_projetos_assinados
):
    st.session_state.pop("projeto_assinado_em_edicao", None)
    id_assinado_em_edicao = None

with st.expander(
    "Empreendimentos já Assinados",
    expanded=(
        id_assinado_em_edicao is not None
        or st.session_state.get("projeto_assinado_exclusao_pendente") is not None
    ),
):
    st.caption(
        "Selecione um lote e informe os parâmetros "
        "para projetar seus recebimentos."
    )
    try:
        lotes_assinados_em_uso = {
            int(lote_id)
            for _, projeto_salvo in projetos_assinados.iterrows()
            if id_assinado_em_edicao is None
            or int(projeto_salvo["id"]) != int(id_assinado_em_edicao)
            for lote_id in json.loads(projeto_salvo["lotes_ids"])
        }
        lotes_assinados_em_uso.update(
            int(lote_id)
            for _, simulacao_salva in simulacoes.iterrows()
            for lote_id in json.loads(simulacao_salva["lotes_ids"])
        )
    except (TypeError, ValueError, json.JSONDecodeError) as erro:
        st.error(f"Não foi possível ler os lotes dos empreendimentos assinados: {erro}")
        st.stop()

    lotes_para_assinar = todos_lotes[
        ~todos_lotes["id"].astype(int).isin(lotes_assinados_em_uso)
    ].copy()
    projeto_assinado_atual = None
    lotes_assinados_atuais: list[int] = []
    if id_assinado_em_edicao is not None:
        projeto_assinado_atual = projetos_assinados.loc[
            projetos_assinados["id"].astype(int)
            == int(id_assinado_em_edicao)
        ].iloc[0]
        lotes_assinados_atuais = [
            int(lote_id)
            for lote_id in json.loads(projeto_assinado_atual["lotes_ids"])
        ]
        lotes_invalidos = sorted(
            set(lotes_assinados_atuais)
            - set(lotes_para_assinar["id"].astype(int))
        )
        if lotes_invalidos:
            st.warning(
                "Alguns lotes deste empreendimento não estão mais disponíveis "
                f"para seleção ({', '.join(map(str, lotes_invalidos))}). "
                "Selecione novamente os lotes antes de salvar."
            )

    chave_form_assinado = (
        f"editar_{int(id_assinado_em_edicao)}_"
        f"{st.session_state.get('projeto_assinado_edicao_token', 0)}"
        if id_assinado_em_edicao is not None
        else "adicionar"
    )
    opcoes_lotes_assinados = {
        (
            f"{int(linha.id)} — {linha.lotes} — {linha.status} — "
            f"{formatar_moeda(float(linha.vgv_esperado))}"
        ): int(linha.id)
        for linha in lotes_para_assinar.itertuples(index=False)
    }
    rotulos_lotes_assinados_atuais = [
        rotulo
        for rotulo, lote_id in opcoes_lotes_assinados.items()
        if lote_id in lotes_assinados_atuais
    ]
    with st.form(f"form_projeto_assinado_{chave_form_assinado}"):
        if projeto_assinado_atual is None:
            st.markdown("**Novo empreendimento assinado**")
        else:
            st.markdown(
                f"**Editando: {projeto_assinado_atual['nome']}**"
            )
        nome_assinado = st.text_input(
            "Nome do empreendimento",
            value=(
                str(projeto_assinado_atual["nome"])
                if projeto_assinado_atual is not None
                else ""
            ),
            key=f"nome_projeto_assinado_{chave_form_assinado}",
        )
        data_assinatura_assinado_salva = (
            projeto_assinado_atual.get("data_assinatura_contrato")
            if projeto_assinado_atual is not None
            else None
        )
        data_assinatura_assinado = st.date_input(
            "Data de Assinatura do Contrato",
            value=(
                pd.Timestamp(data_assinatura_assinado_salva).date()
                if pd.notna(data_assinatura_assinado_salva)
                else None
            ),
            format="DD/MM/YYYY",
            help="Opcional.",
            key=f"data_assinatura_assinado_{chave_form_assinado}",
        )
        data_registro_assinado_salva = (
            projeto_assinado_atual.get("data_registro_incorporacao")
            if projeto_assinado_atual is not None
            else None
        )
        data_registro_assinado = st.date_input(
            "Data de Registro da Incorporação",
            value=(
                pd.Timestamp(data_registro_assinado_salva).date()
                if pd.notna(data_registro_assinado_salva)
                else None
            ),
            format="DD/MM/YYYY",
            help="Opcional.",
            key=f"data_registro_assinado_{chave_form_assinado}",
        )
        data_lancamento_assinado = st.date_input(
            "Data do lançamento",
            value=(
                date.fromisoformat(
                    str(projeto_assinado_atual["data_lancamento"])
                )
                if projeto_assinado_atual is not None
                else date(ANO_INICIAL, 1, 1)
            ),
            min_value=date(ANO_INICIAL, 1, 1),
            max_value=date(ANO_FINAL, 12, 31),
            format="DD/MM/YYYY",
            key=f"data_lancamento_assinado_{chave_form_assinado}",
        )
        lotes_assinados_rotulos = st.multiselect(
            "Lotes do empreendimento",
            options=list(opcoes_lotes_assinados),
            default=rotulos_lotes_assinados_atuais,
            key=f"lotes_assinados_{chave_form_assinado}",
        )
        col_prazos_assinados, col_vendas_assinadas = st.columns(2)
        prazo_inicio_assinado = col_prazos_assinados.number_input(
            "Meses até início da obra",
            min_value=0,
            value=(
                int(projeto_assinado_atual["prazo_inicio"])
                if projeto_assinado_atual is not None
                else 6
            ),
            step=1,
            key=f"prazo_inicio_assinado_{chave_form_assinado}",
        )
        duracao_obra_assinada = col_prazos_assinados.number_input(
            "Duração da obra (meses)",
            min_value=1,
            value=(
                int(projeto_assinado_atual["duracao_obra"])
                if projeto_assinado_atual is not None
                else 30
            ),
            step=1,
            key=f"duracao_obra_assinada_{chave_form_assinado}",
        )
        prazo_recebimento_assinado = col_vendas_assinadas.number_input(
            "Meses após a obra até recebimento dos 70%",
            min_value=0,
            value=(
                int(projeto_assinado_atual["prazo_recebimento"])
                if projeto_assinado_atual is not None
                else 6
            ),
            step=1,
            key=f"prazo_recebimento_assinado_{chave_form_assinado}",
        )
        meses_vendas_assinados = col_vendas_assinadas.number_input(
            "Duração da curva de vendas (meses)",
            min_value=1,
            value=(
                int(projeto_assinado_atual["meses_vendas"])
                if projeto_assinado_atual is not None
                else 10
            ),
            step=1,
            key=f"meses_vendas_assinado_{chave_form_assinado}",
        )
        st.caption(
            "A projeção considera vendas lineares; 30% são recebidos durante "
            "a obra e 70% em parcela única após a obra."
        )
        salvar_assinado = st.form_submit_button(
            "Salvar alterações"
            if projeto_assinado_atual is not None
            else "Adicionar empreendimento assinado",
            type="primary",
            width="stretch",
        )

    if salvar_assinado:
        novo_projeto_assinado = {
            "nome": nome_assinado,
            "data_assinatura_contrato": data_assinatura_assinado,
            "data_registro_incorporacao": data_registro_assinado,
            "data_lancamento": data_lancamento_assinado,
            "lotes_ids": [
                opcoes_lotes_assinados[rotulo]
                for rotulo in lotes_assinados_rotulos
            ],
            "prazo_inicio": prazo_inicio_assinado,
            "duracao_obra": duracao_obra_assinada,
            "prazo_recebimento": prazo_recebimento_assinado,
            "meses_vendas": meses_vendas_assinados,
            "percentual_obra": 0.3,
            "percentual_final": 0.7,
        }
        try:
            if projeto_assinado_atual is None:
                salvar_projeto_assinado(
                    novo_projeto_assinado,
                    todos_lotes,
                    projetos_assinados,
                    CAMINHO_CONFIG,
                    simulacoes_salvas=simulacoes,
                )
            else:
                atualizar_projeto_assinado(
                    int(id_assinado_em_edicao),
                    novo_projeto_assinado,
                    todos_lotes,
                    projetos_assinados,
                    CAMINHO_CONFIG,
                    simulacoes_salvas=simulacoes,
                )
        except (OSError, sqlite3.Error, ValueError) as erro:
            st.error(f"Não foi possível salvar o empreendimento assinado: {erro}")
        else:
            st.session_state[
                "projeto_assinado_atualizado"
                if projeto_assinado_atual is not None
                else "projeto_assinado_salvo"
            ] = True
            st.session_state.pop("projeto_assinado_em_edicao", None)
            st.rerun()

    if projeto_assinado_atual is not None and st.button(
        "Cancelar edição",
        key=f"cancelar_edicao_assinado_{int(id_assinado_em_edicao)}",
    ):
        st.session_state.pop("projeto_assinado_em_edicao", None)
        st.rerun()

    if projetos_assinados.empty:
        st.info("Ainda não há empreendimentos assinados cadastrados.")
    else:
        tabela_assinados = tabela_despesas_simuladas(
            projetos_assinados,
            todos_lotes,
        ).rename(
            columns={
                "nome": "Empreendimento",
                "lotes": "Lotes assinados",
                "valor_total": "VGV esperado",
                "data_assinatura_contrato": "Data de Assinatura do Contrato",
                "data_registro_incorporacao": "Data de Registro da Incorporação",
                "data_lancamento": "Data de lançamento",
            }
        )
        tabela_assinados["VGV esperado"] = tabela_assinados[
            "VGV esperado"
        ].map(formatar_moeda)
        for coluna in (
            "Data de Assinatura do Contrato",
            "Data de Registro da Incorporação",
            "Data de lançamento",
        ):
            tabela_assinados[coluna] = tabela_assinados[coluna].map(formatar_data)
        st.dataframe(tabela_assinados, hide_index=True, width="stretch")

        nomes_assinados_por_id = {
            int(linha.id): str(linha.nome)
            for linha in projetos_assinados.itertuples(index=False)
        }
        id_assinado_selecionado = st.selectbox(
            "Selecione um empreendimento assinado para editar ou excluir",
            options=list(nomes_assinados_por_id),
            format_func=lambda valor: nomes_assinados_por_id[int(valor)],
            key="projeto_assinado_selecionado",
        )
        col_editar_assinado, col_excluir_assinado = st.columns(2)
        if col_editar_assinado.button(
            "Editar empreendimento assinado",
            key="editar_projeto_assinado",
            width="stretch",
        ):
            st.session_state["projeto_assinado_em_edicao"] = int(
                id_assinado_selecionado
            )
            st.session_state["projeto_assinado_edicao_token"] = (
                int(st.session_state.get("projeto_assinado_edicao_token", 0))
                + 1
            )
            st.session_state.pop("projeto_assinado_exclusao_pendente", None)
            st.rerun()
        if col_excluir_assinado.button(
            "Excluir empreendimento assinado",
            key="solicitar_exclusao_projeto_assinado",
            width="stretch",
        ):
            st.session_state[
                "projeto_assinado_exclusao_pendente"
            ] = int(id_assinado_selecionado)
            st.session_state.pop("projeto_assinado_em_edicao", None)
            st.rerun()

        exclusao_assinado_pendente = st.session_state.get(
            "projeto_assinado_exclusao_pendente"
        )
        if exclusao_assinado_pendente is not None:
            nome_assinado_pendente = nomes_assinados_por_id.get(
                int(exclusao_assinado_pendente)
            )
            if nome_assinado_pendente is None:
                st.session_state.pop(
                    "projeto_assinado_exclusao_pendente",
                    None,
                )
                st.rerun()
            st.warning(
                "Confirma a exclusão do empreendimento assinado "
                f"**{nome_assinado_pendente}**?"
            )
            col_confirmar_assinado, col_cancelar_assinado = st.columns(2)
            confirmar_exclusao_assinado = col_confirmar_assinado.button(
                "Confirmar exclusão",
                key="confirmar_exclusao_projeto_assinado",
                type="primary",
                width="stretch",
            )
            cancelar_exclusao_assinado = col_cancelar_assinado.button(
                "Cancelar",
                key="cancelar_exclusao_projeto_assinado",
                width="stretch",
            )
        else:
            confirmar_exclusao_assinado = False
            cancelar_exclusao_assinado = False

        if confirmar_exclusao_assinado:
            try:
                excluir_projeto_assinado(
                    int(exclusao_assinado_pendente),
                    CAMINHO_CONFIG,
                )
            except (OSError, sqlite3.Error, ValueError) as erro:
                st.error(f"Não foi possível excluir o empreendimento assinado: {erro}")
            else:
                st.session_state.pop(
                    "projeto_assinado_exclusao_pendente",
                    None,
                )
                st.session_state["projeto_assinado_excluido"] = True
                st.rerun()
        if cancelar_exclusao_assinado:
            st.session_state.pop(
                "projeto_assinado_exclusao_pendente",
                None,
            )
            st.rerun()

simulacao_em_edicao = st.session_state.get("simulacao_em_edicao")
ids_simulacoes = set(simulacoes["id"].astype(int)) if not simulacoes.empty else set()
if simulacao_em_edicao is not None and int(simulacao_em_edicao) not in ids_simulacoes:
    st.session_state.pop("simulacao_em_edicao", None)
    simulacao_em_edicao = None

with st.expander(
    "Novos lançamentos",
    expanded=simulacao_em_edicao is not None,
):
    try:
        lotes_em_uso_por_outras = {
            int(lote_id)
            for _, simulacao_salva in simulacoes.iterrows()
            if simulacao_em_edicao is None
            or int(simulacao_salva["id"]) != int(simulacao_em_edicao)
            for lote_id in json.loads(simulacao_salva["lotes_ids"])
        }
        lotes_em_uso_por_outras.update(
            int(lote_id)
            for _, projeto_salvo in projetos_assinados.iterrows()
            for lote_id in json.loads(projeto_salvo["lotes_ids"])
        )
    except (TypeError, ValueError, json.JSONDecodeError) as erro:
        st.error(f"Não foi possível ler os lotes das simulações salvas: {erro}")
        st.stop()

    lotes_para_simular = todos_lotes[
        ~todos_lotes["id"].astype(int).isin(lotes_em_uso_por_outras)
    ].copy()
    st.caption(
        "Selecione um lote para compor um empreendimento. "
        "O VGV será a soma do VGV esperado dos lotes escolhidos."
    )

    simulacao_atual = None
    lotes_atuais: list[int] = []
    if simulacao_em_edicao is not None:
        simulacao_atual = simulacoes.loc[
            simulacoes["id"].astype(int) == int(simulacao_em_edicao)
        ].iloc[0]
        lotes_atuais = [
            int(lote_id) for lote_id in json.loads(simulacao_atual["lotes_ids"])
        ]
        lotes_atuais_invalidos = sorted(
            set(lotes_atuais)
            - set(lotes_para_simular["id"].astype(int))
        )
        if lotes_atuais_invalidos:
            st.warning(
                "Alguns lotes desta simulação não estão mais disponíveis "
                f"({', '.join(map(str, lotes_atuais_invalidos))}). "
                "Selecione novamente os lotes válidos antes de salvar."
            )

    chave_form = (
        f"editar_{int(simulacao_em_edicao)}_"
        f"{st.session_state.get('simulacao_edicao_token', 0)}"
        if simulacao_em_edicao is not None
        else "adicionar"
    )
    opcoes_lotes = {
        (
            f"{int(linha.id)} — {linha.lotes} — {linha.status} — "
            f"{formatar_moeda(float(linha.vgv_esperado))}"
        ): int(linha.id)
        for linha in lotes_para_simular.itertuples(index=False)
    }
    rotulos_lotes_atuais = [
        rotulo
        for rotulo, lote_id in opcoes_lotes.items()
        if lote_id in lotes_atuais
    ]
    with st.form(f"form_simulacao_{chave_form}"):
        if simulacao_atual is None:
            st.markdown("**NovoLançamento**")
        else:
            st.markdown(f"**Editando: {simulacao_atual['nome']}**")
        nome_simulacao = st.text_input(
            "Nome do empreendimento",
            value=(
                str(simulacao_atual["nome"])
                if simulacao_atual is not None
                else ""
            ),
            key=f"nome_simulacao_{chave_form}",
        )
        data_assinatura_simulacao_salva = (
            simulacao_atual.get("data_assinatura_contrato")
            if simulacao_atual is not None
            else None
        )
        data_assinatura_simulacao = st.date_input(
            "Data de Assinatura do Contrato",
            value=(
                pd.Timestamp(data_assinatura_simulacao_salva).date()
                if pd.notna(data_assinatura_simulacao_salva)
                else None
            ),
            format="DD/MM/YYYY",
            help="Opcional.",
            key=f"data_assinatura_simulacao_{chave_form}",
        )
        data_registro_simulacao_salva = (
            simulacao_atual.get("data_registro_incorporacao")
            if simulacao_atual is not None
            else None
        )
        data_registro_simulacao = st.date_input(
            "Data de Registro da Incorporação",
            value=(
                pd.Timestamp(data_registro_simulacao_salva).date()
                if pd.notna(data_registro_simulacao_salva)
                else None
            ),
            format="DD/MM/YYYY",
            help="Opcional.",
            key=f"data_registro_simulacao_{chave_form}",
        )
        data_lancamento = st.date_input(
            "Data do Lançamento",
            value=(
                date.fromisoformat(str(simulacao_atual["data_lancamento"]))
                if simulacao_atual is not None
                else date(ANO_INICIAL, 1, 1)
            ),
            min_value=date(ANO_INICIAL, 1, 1),
            max_value=date(ANO_FINAL, 12, 31),
            format="DD/MM/YYYY",
            key=f"data_lancamento_{chave_form}",
        )
        lotes_selecionados_rotulos = st.multiselect(
            "Lotes do empreendimento",
            options=list(opcoes_lotes),
            default=rotulos_lotes_atuais,
            help="Um lote não pode ser vinculado a mais de um empreendimento.",
            key=f"lotes_simulacao_{chave_form}",
        )
        col_prazos, col_vendas = st.columns(2)
        prazo_inicio = col_prazos.number_input(
            "Meses até início da obra",
            min_value=0,
            value=(
                int(simulacao_atual["prazo_inicio"])
                if simulacao_atual is not None
                else 6
            ),
            step=1,
            key=f"prazo_inicio_{chave_form}",
        )
        duracao_obra = col_prazos.number_input(
            "Duração da obra (meses)",
            min_value=1,
            value=(
                int(simulacao_atual["duracao_obra"])
                if simulacao_atual is not None
                else 30
            ),
            step=1,
            key=f"duracao_obra_{chave_form}",
        )
        prazo_recebimento = col_vendas.number_input(
            "Meses após a obra até recebimento dos 70%",
            min_value=0,
            value=(
                int(simulacao_atual["prazo_recebimento"])
                if simulacao_atual is not None
                else 6
            ),
            step=1,
            key=f"prazo_recebimento_{chave_form}",
        )
        meses_vendas = col_vendas.number_input(
            "Duração da curva de vendas (meses)",
            min_value=1,
            value=(
                int(simulacao_atual["meses_vendas"])
                if simulacao_atual is not None
                else 10
            ),
            step=1,
            key=f"meses_vendas_{chave_form}",
        )
        st.caption(
            "Simulação da Curva de Vendas: vendas lineares em 10 meses; 30% recebido durante a "
            "obra, de acordo com as vendas, e 70% em parcela única após a obra."
        )
        salvar_simulacao_btn = st.form_submit_button(
            "Salvar alterações"
            if simulacao_atual is not None
            else "Adicionar simulação",
            type="primary",
            width="stretch",
        )

    if salvar_simulacao_btn:
        nova_simulacao = {
            "nome": nome_simulacao,
            "data_assinatura_contrato": data_assinatura_simulacao,
            "data_registro_incorporacao": data_registro_simulacao,
            "data_lancamento": data_lancamento,
            "lotes_ids": [
                opcoes_lotes[rotulo]
                for rotulo in lotes_selecionados_rotulos
            ],
            "prazo_inicio": prazo_inicio,
            "duracao_obra": duracao_obra,
            "prazo_recebimento": prazo_recebimento,
            "meses_vendas": meses_vendas,
            "percentual_obra": 0.3,
            "percentual_final": 0.7,
        }
        try:
            if simulacao_atual is None:
                salvar_simulacao(
                    nova_simulacao,
                    todos_lotes,
                    simulacoes,
                    CAMINHO_CONFIG,
                    empreendimentos_assinados=projetos_assinados,
                )
            else:
                atualizar_simulacao(
                    int(simulacao_em_edicao),
                    nova_simulacao,
                    lotes_para_simular,
                    simulacoes,
                    CAMINHO_CONFIG,
                    empreendimentos_assinados=projetos_assinados,
                )
        except (OSError, sqlite3.Error, ValueError) as erro:
            acao = (
                "salvar as alterações da simulação"
                if simulacao_atual is not None
                else "adicionar a simulação"
            )
            st.error(f"Não foi possível {acao}: {erro}")
        else:
            if simulacao_atual is None:
                st.session_state["simulacao_salva"] = True
            else:
                st.session_state.pop("simulacao_em_edicao", None)
                st.session_state["simulacao_atualizada"] = True
            st.rerun()

    if simulacao_atual is not None and st.button(
        "Cancelar edição",
        key=f"cancelar_edicao_{int(simulacao_em_edicao)}",
    ):
        st.session_state.pop("simulacao_em_edicao", None)
        st.rerun()

    if simulacoes.empty:
        st.info("Ainda não há empreendimentos simulados.")
    else:
        tabela_simulacoes = tabela_despesas_simuladas(
            simulacoes,
            todos_lotes,
        ).rename(
            columns={
                "nome": "Empreendimento",
                "lotes": "Lotes",
                "valor_total": "VGV esperado",
                "data_assinatura_contrato": "Data de Assinatura do Contrato",
                "data_registro_incorporacao": "Data de Registro da Incorporação",
                "data_lancamento": "Lançamento",
            }
        )
        tabela_simulacoes["VGV esperado"] = tabela_simulacoes[
            "VGV esperado"
        ].map(formatar_moeda)
        for coluna in (
            "Data de Assinatura do Contrato",
            "Data de Registro da Incorporação",
            "Lançamento",
        ):
            tabela_simulacoes[coluna] = tabela_simulacoes[coluna].map(formatar_data)
        st.dataframe(tabela_simulacoes, hide_index=True, width="stretch")

        nomes_por_id = {
            int(linha.id): str(linha.nome)
            for linha in simulacoes.itertuples(index=False)
        }
        id_selecionado = st.selectbox(
            "Selecione uma simulação para editar ou excluir",
            options=list(nomes_por_id),
            format_func=lambda valor: nomes_por_id[int(valor)],
            key="simulacao_selecionada",
        )
        col_editar, col_excluir = st.columns(2)
        if col_editar.button(
            "Editar simulação",
            key="editar_simulacao",
            width="stretch",
        ):
            st.session_state["simulacao_em_edicao"] = int(id_selecionado)
            st.session_state["simulacao_edicao_token"] = (
                int(st.session_state.get("simulacao_edicao_token", 0)) + 1
            )
            st.session_state.pop("simulacao_exclusao_pendente", None)
            st.rerun()
        if col_excluir.button(
            "Excluir simulação",
            key="solicitar_exclusao_simulacao",
            width="stretch",
        ):
            st.session_state["simulacao_exclusao_pendente"] = int(id_selecionado)
            st.session_state.pop("simulacao_em_edicao", None)
            st.rerun()

        exclusao_pendente = st.session_state.get("simulacao_exclusao_pendente")
        if exclusao_pendente is not None:
            nome_exclusao = nomes_por_id.get(int(exclusao_pendente))
            if nome_exclusao is None:
                st.session_state.pop("simulacao_exclusao_pendente", None)
                st.rerun()
            st.warning(f"Confirma a exclusão da simulação **{nome_exclusao}**?")
            col_confirmar, col_cancelar = st.columns(2)
            confirmar_exclusao = col_confirmar.button(
                "Confirmar exclusão",
                key="confirmar_exclusao_simulacao",
                type="primary",
                width="stretch",
            )
            cancelar_exclusao = col_cancelar.button(
                "Cancelar",
                key="cancelar_exclusao_simulacao",
                width="stretch",
            )
        else:
            confirmar_exclusao = False
            cancelar_exclusao = False

        if confirmar_exclusao:
            try:
                excluir_simulacao(int(exclusao_pendente), CAMINHO_CONFIG)
            except (OSError, sqlite3.Error, ValueError) as erro:
                st.error(f"Não foi possível excluir a simulação: {erro}")
            else:
                st.session_state.pop("simulacao_exclusao_pendente", None)
                st.session_state["simulacao_excluida"] = True
                st.rerun()
        if cancelar_exclusao:
            st.session_state.pop("simulacao_exclusao_pendente", None)
            st.rerun()

try:
    projetos_assinados_projetados, mensal_assinado = projetar_simulacoes(
        projetos_assinados,
        todos_lotes,
    )
    recebimentos_assinados = (
        projetos_assinados_projetados.rename(
            columns={"nome": "projeto", "recebimento": "valor"}
        )[["mes", "projeto", "valor"]]
        if {"nome", "recebimento"}.issubset(
            projetos_assinados_projetados.columns
        )
        else pd.DataFrame(columns=["mes", "projeto", "valor"])
    )
    projetos_simulados, mensal_simulado = projetar_simulacoes(
        simulacoes,
        todos_lotes,
    )
    ano_final_cronograma = calcular_ano_final_recebimentos(
        projetos_assinados_projetados,
        projetos_simulados,
    )
    cronograma_completo = consolidar_cronograma(
        recebimentos_assinados,
        mensal_simulado,
    )
except (TypeError, ValueError, KeyError) as erro:
    st.error(f"Não foi possível projetar os recebimentos: {erro}")
    st.stop()

fim_horizonte = pd.Period(f"{ano_final_cronograma}-12", freq="M")
cronograma = cronograma_completo[
    cronograma_completo["mes"] <= fim_horizonte
].copy()
total_real = float(cronograma["reais"].sum())
total_simulado = float(cronograma["simulados"].sum())
total_consolidado = float(cronograma["consolidado"].sum())

st.subheader("Resumo do cronograma de incorporações")
metricas = st.columns(3)
metricas[0].metric(
    "Recebimentos de Empreendimentos já Assinados",
    formatar_moeda(total_real),
)
metricas[1].metric("Recebimentos de Novos Lançamentos", formatar_moeda(total_simulado))
metricas[2].metric("Total consolidado", formatar_moeda(total_consolidado))

anos = cronograma.groupby("ano", as_index=False).agg(
    reais=("reais", "sum"),
    simulados=("simulados", "sum"),
    consolidado=("consolidado", "sum"),
)
meta_anual_milhoes_grafico = int(
    st.session_state.get(CHAVE_META_ANUAL, 10)
)
meta_anual_grafico = meta_anual_milhoes_grafico * 1_000_000
destacar_anos_abaixo_meta = bool(
    st.session_state.get(CHAVE_META_ANUAL_ALTERADA, False)
)
contornos_barras = [
    COR_DESTAQUE_META
    if destacar_anos_abaixo_meta and total < meta_anual_grafico
    else "rgba(0,0,0,0)"
    for total in anos["consolidado"]
]
fig_anual = go.Figure()
fig_anual.add_trace(
    go.Bar(
        x=anos["ano"],
        y=anos["reais"],
        name="Empreendimentos já assinados",
        marker_color=COR_REAL,
        marker_line=dict(color=contornos_barras, width=2),
        hovertemplate="Ano %{x}<br>Assinados: R$ %{y:,.2f}<extra></extra>",
    )
)
fig_anual.add_trace(
    go.Bar(
        x=anos["ano"],
        y=anos["simulados"],
        name="Novos Lançamentos",
        marker_color=COR_SIMULADO,
        marker_line=dict(color=contornos_barras, width=2),
        hovertemplate="Ano %{x}<br>Simulados: R$ %{y:,.2f}<extra></extra>",
    )
)
fig_anual.update_layout(
    title="Recebimentos anuais: Assinados + Novos Lançamentos",
    barmode="stack",
    separators=",.",
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    yaxis=dict(tickprefix="R$ ", tickformat=",.0f"),
)
st.plotly_chart(fig_anual, width="stretch", theme="streamlit")

proporcoes_colunas_filtros = [1.5, 1, 1]
col_intervalo, col_limite, col_meta = st.columns(proporcoes_colunas_filtros)
chave_intervalo = "intervalo_anos_cronograma"
intervalo_atual = st.session_state.get(chave_intervalo)
if intervalo_atual is not None:
    ano_inicio_atual = max(
        ANO_INICIAL,
        min(int(intervalo_atual[0]), ano_final_cronograma),
    )
    ano_fim_atual = max(
        ano_inicio_atual,
        min(int(intervalo_atual[1]), ano_final_cronograma),
    )
    st.session_state[chave_intervalo] = (
        ano_inicio_atual,
        ano_fim_atual,
    )
if ano_final_cronograma == ANO_INICIAL:
    intervalo_anos = (ANO_INICIAL, ANO_INICIAL)
    col_intervalo.markdown(
        f"**Período de avaliação do Cronograma:** {ANO_INICIAL}"
    )
else:
    intervalo_anos = col_intervalo.slider(
        "Intervalo para avaliação do Cronograma",
        min_value=ANO_INICIAL,
        max_value=ano_final_cronograma,
        value=(ANO_INICIAL, min(ANO_INICIAL + 5, ano_final_cronograma)),
        step=1,
        key=chave_intervalo,
    )
limite_sem_receita = col_limite.slider(
    "Máximo de meses sem recebimentos das Incorporações",
    min_value=1,
    max_value=36,
    value=3,
    step=1,
)
meta_anual_milhoes = col_meta.slider(
    "Meta anual de recebimentos (R$ milhões)",
    min_value=1,
    max_value=30,
    value=10,
    step=1,
    format="%d mi",
    key=CHAVE_META_ANUAL,
    on_change=registrar_alteracao_meta_anual,
)
inicio_periodo = pd.Period(f"{intervalo_anos[0]}-01", freq="M")
fim_periodo = pd.Period(f"{intervalo_anos[1]}-12", freq="M")
mensal_filtrado = cronograma[
    cronograma["mes"].between(inicio_periodo, fim_periodo)
].copy()
meta_anual = float(meta_anual_milhoes * 1_000_000)
anos_abaixo_da_meta = contar_anos_abaixo_da_meta(
    anos,
    intervalo_anos[0],
    intervalo_anos[1],
    meta_anual,
)
intervalos_sem_receita = calcular_intervalos_sem_receita(cronograma)
if intervalos_sem_receita.empty:
    maior_intervalo = 0
    status_intervalo = "Sem meses sem recebimentos"
else:
    maior_intervalo = int(intervalos_sem_receita["meses"].max())
    status_intervalo = (
        "Acima do limite"
        if maior_intervalo > limite_sem_receita
        else "Dentro do limite"
    )

col_total_periodo, col_intervalo_sem_receita, col_anos_abaixo_meta = st.columns(
    proporcoes_colunas_filtros
)
col_total_periodo.metric(
    f"Recebimento consolidado no período "
    f"{intervalo_anos[0]}–{intervalo_anos[1]}",
    formatar_moeda(float(mensal_filtrado["consolidado"].sum())),
)
col_intervalo_sem_receita.metric(
    f"Maior intervalo sem recebimentos · {status_intervalo}",
    f"{maior_intervalo} meses",
)
col_anos_abaixo_meta.metric(
    f"Anos com recebimentos abaixo de {formatar_moeda(meta_anual)}",
    anos_abaixo_da_meta,
)

fig_mensal = go.Figure()
fig_mensal.add_trace(
    go.Bar(
        x=mensal_filtrado["mes"].astype(str),
        y=mensal_filtrado["reais"],
        name="Empreendimentos já assinados",
        marker_color=COR_REAL,
    )
)
fig_mensal.add_trace(
    go.Bar(
        x=mensal_filtrado["mes"].astype(str),
        y=mensal_filtrado["simulados"],
        name="Novos Lançamentos",
        marker_color=COR_SIMULADO,
    )
)
fig_mensal.update_layout(
    title="Detalhe mensal de recebimentos",
    barmode="stack",
    separators=",.",
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    xaxis=dict(tickangle=-45),
    yaxis=dict(tickprefix="R$ ", tickformat=",.0f"),
)
st.plotly_chart(fig_mensal, width="stretch", theme="streamlit")

with st.expander("Detalhamento mensal por empreendimento", expanded=False):
    meses_periodo = pd.period_range(inicio_periodo, fim_periodo, freq="M")
    if recebimentos_assinados.empty:
        detalhamento_assinados = pd.DataFrame(index=meses_periodo)
    else:
        detalhamento_assinados = recebimentos_assinados.pivot_table(
            index="mes",
            columns="projeto",
            values="valor",
            aggfunc="sum",
            fill_value=0.0,
        ).reindex(index=meses_periodo, fill_value=0.0)
        detalhamento_assinados.columns = [
            f"Assinado — {nome}" for nome in detalhamento_assinados.columns
        ]
    if projetos_simulados.empty or not {"nome", "recebimento"}.issubset(
        projetos_simulados.columns
    ):
        detalhamento_simulados = pd.DataFrame(index=meses_periodo)
    else:
        detalhamento_simulados = projetos_simulados.pivot_table(
            index="mes",
            columns="nome",
            values="recebimento",
            aggfunc="sum",
            fill_value=0.0,
        ).reindex(meses_periodo, fill_value=0.0)
        detalhamento_simulados.columns = [
            f"Simulado — {nome}" for nome in detalhamento_simulados.columns
        ]
    detalhamento = detalhamento_assinados.join(
        detalhamento_simulados,
        how="outer",
    ).fillna(0.0)
    detalhamento.index.name = "Mês"
    detalhamento["Total mensal"] = detalhamento.sum(axis=1)
    detalhamento = detalhamento.reset_index()
    detalhamento["Mês"] = detalhamento["Mês"].astype(str)
    for coluna in detalhamento.columns[1:]:
        detalhamento[coluna] = detalhamento[coluna].map(formatar_moeda)
    st.dataframe(detalhamento, hide_index=True, width="stretch")

tabela_anual = anos.rename(
    columns={
        "ano": "Ano",
        "reais": "Recebimentos já assinados",
        "simulados": "Recebimentos de novos lançamentos",
        "consolidado": "Total consolidado",
    }
).copy()
for coluna in (
    "Recebimentos já assinados",
    "Recebimentos de novos lançamentos",
    "Total consolidado",
):
    tabela_anual[coluna] = tabela_anual[coluna].map(formatar_moeda)
with st.expander("Tabela de recebimentos por ano", expanded=False):
    st.dataframe(tabela_anual, hide_index=True, width="stretch")
