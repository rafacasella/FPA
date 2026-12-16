"""Dashboard Streamlit de planejamento orçamentário — DEMO com dados sintéticos."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from storage import sincronizar_e_carregar
from synthetic_data import ANO, SEMENTE, gerar_dados

COR_PRIMARIA = "#E8575A"
COR_ORCADO = "#2E6F40"
COR_REALIZADO = "#68BA7F"
COR_POSITIVO = "#4C78A8"
COR_NEGATIVO = "#E8575A"
COR_NEUTRO = "#8A8F98"
COR_POSITIVO_SIMULADO = "#A8E9B1"
COR_NEGATIVO_SIMULADO = "#F29A9D"
COR_NEUTRO_SIMULADO = "#C4C8CE"
COR_SALDO_ACUMULADO = "#9400D3"
# Empreendimentos fictícios sobre os quais os cenários são simulados.
EMPREENDIMENTO_VENDAS = "1001"  # Empreendimento A (curva de vendas)
EMPREENDIMENTO_OBRAS = "1002"  # Empreendimento B (obras)

st.set_page_config(
    page_title="Planejamento Orçamentário — Demo",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    [data-testid="stMetricValue"] {
        font-size: 1.45rem;
    }
    .st-key-kpi-lucro-liquido,
    .st-key-kpi-saldo-final {
        border-color: var(--primary-color);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def formatar_moeda(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def formatar_variacao_moeda(valor: float) -> str:
    sinal = "+" if valor > 0 else "−" if valor < 0 else ""
    return f"{sinal}{formatar_moeda(abs(valor))}"


def formatar_percentual(valor: float | None) -> str:
    if valor is None:
        return "—"
    return f"{valor:,.2f}%".replace(",", "X").replace(".", ",").replace("X", ".")


def formatar_variacao_percentual(valor: float) -> str:
    sinal = "+" if valor > 0 else "−" if valor < 0 else ""
    pontos_percentuais = (
        f"{abs(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    )
    return f"{sinal}{pontos_percentuais} p.p."


def cores_por_sinal(valores: pd.Series) -> list[str]:
    return [
        COR_POSITIVO if valor > 0 else COR_NEGATIVO if valor < 0 else COR_NEUTRO
        for valor in valores
    ]


def cores_simuladas_por_sinal(valores: pd.Series) -> list[str]:
    return [
        COR_POSITIVO_SIMULADO
        if valor > 0
        else COR_NEGATIVO_SIMULADO
        if valor < 0
        else COR_NEUTRO_SIMULADO
        for valor in valores
    ]


@st.cache_data(show_spinner="Gerando dados sintéticos e sincronizando o banco...")
def carregar_dados():
    detalhe, indicadores = gerar_dados()
    detalhe, indicadores, _ = sincronizar_e_carregar(detalhe, indicadores)
    return detalhe, indicadores


st.title("Planejamento Orçamentário — Demo")
st.info(
    "Demonstração com **dados sintéticos** (empresa, empreendimentos e valores "
    "fictícios). Metodologia e código são reais; os números de negócio são simulados."
)

df_detalhe, df_indicadores = carregar_dados()

aba_visao_geral, aba_andamento = st.tabs(
    ["Orçamento", "Orçado x Realizado"]
)

with aba_visao_geral:
    meses = (
        df_indicadores[["mes", "mes_label"]]
        .drop_duplicates()
        .sort_values("mes")
        .reset_index(drop=True)
    )
    rotulos_meses = meses["mes_label"].tolist()
    col_periodo, col_mes_referencia = st.columns(2)
    modo_periodo = col_periodo.selectbox(
        "Período",
        options=["Acumulado até o mês", "Somente um mês"],
        key="orcamento_modo_periodo",
    )
    mes_referencia_label = col_mes_referencia.selectbox(
        "Mês de referência",
        options=rotulos_meses,
        index=len(rotulos_meses) - 1,
        key="orcamento_mes_referencia",
    )
    mes_referencia = meses.loc[
        meses["mes_label"] == mes_referencia_label,
        "mes",
    ].iloc[0]
    mascara_periodo = (
        df_indicadores["mes"] <= mes_referencia
        if modo_periodo == "Acumulado até o mês"
        else df_indicadores["mes"] == mes_referencia
    )
    df_periodo = df_indicadores[mascara_periodo].copy()
    meses_selecionados = df_periodo["mes"].unique().tolist()
    impacto_obras_mensal = pd.DataFrame(
        {
            "mes": meses["mes"],
            "variacao_resultado": 0.0,
        }
    )
    cenario_obras_aplicado = False
    variacao_vendas_mensal = pd.DataFrame(
        {
            "mes": meses["mes"],
            "variacao_receita": 0.0,
        }
    )
    cenario_vendas_aplicado = False

    st.caption(
        f"Período selecionado: **Janeiro a {mes_referencia_label}**"
        if modo_periodo == "Acumulado até o mês"
        else f"Período selecionado: **{mes_referencia_label}**"
    )

    with st.sidebar:
        st.subheader("Cenários mais impactantes no orçamento")
        st.caption("Os controles são independentes e podem ser combinados.")

        aplicar_obras = st.checkbox(
            "Obras — Empreendimento B",
            key="cenario_obras_ativo",
        )
        st.slider(
            "Período do ajuste",
            min_value=1,
            max_value=6,
            value=1,
            step=1,
            format="%d meses",
            disabled=not aplicar_obras,
            key="cenario_obras_periodo_meses",
        )

        aplicar_vendas = st.checkbox(
            "Curva de Vendas — Empreendimento A",
            key="cenario_vendas_ativo",
        )
        st.slider(
            "Variação da receita",
            min_value=-50,
            max_value=50,
            value=0,
            step=1,
            format="%d%%",
            disabled=not aplicar_vendas,
            key="cenario_vendas_percentual",
        )

    if aplicar_vendas:
        vendas_empreendimento_a = df_detalhe[
            (df_detalhe["codigo_empreendimento"] == EMPREENDIMENTO_VENDAS)
            & (df_detalhe["codigo"] == "1.01.01.04")
        ]

        if vendas_empreendimento_a.empty:
            st.error(
                "Não foi possível simular a Curva de Vendas: não encontrei "
                "a receita de venda de lotes do Empreendimento A nos dados."
            )
        else:
            percentual_vendas = (
                st.session_state["cenario_vendas_percentual"] / 100
            )
            cenario_vendas_aplicado = True
            variacao_vendas_mensal = (
                vendas_empreendimento_a.groupby("mes", as_index=False)["orcado"]
                .sum()
            )
            variacao_vendas_mensal["variacao_receita"] = (
                variacao_vendas_mensal["orcado"] * percentual_vendas
            )
            variacao_vendas_mensal = variacao_vendas_mensal[
                ["mes", "variacao_receita"]
            ]

    if aplicar_obras:
        obras_linha = df_detalhe[
            (df_detalhe["codigo_empreendimento"] == EMPREENDIMENTO_OBRAS)
            & (df_detalhe["codigo"] == "2.01.01.05")
            & (df_detalhe["conta"] == "Serviços Terceirizados e Empreiteiros")
        ]

        if obras_linha.empty:
            st.error(
                "Não foi possível simular Obras: não encontrei a conta "
                "2.01.01.05 — Serviços Terceirizados e Empreiteiros "
                "nos dados."
            )
        else:
            cenario_obras_aplicado = True
            obras_cenario = obras_linha.groupby(
                ["mes", "mes_label"],
                as_index=False,
            )["orcado"].sum()
            obras_cenario["orcado_original"] = obras_cenario["orcado"].abs()
            obras_cenario["orcado_simulado"] = obras_cenario["orcado_original"]

            meses_deslocamento = st.session_state[
                "cenario_obras_periodo_meses"
            ]
            valores_simulados = [0.0] * len(obras_cenario)
            for indice, valor_original in enumerate(
                obras_cenario["orcado_original"]
            ):
                indice_destino = indice + meses_deslocamento
                if indice_destino < len(valores_simulados):
                    valores_simulados[indice_destino] += valor_original

            obras_cenario["orcado_simulado"] = valores_simulados
            obras_cenario["variacao_resultado"] = (
                obras_cenario["orcado_original"]
                - obras_cenario["orcado_simulado"]
            )
            impacto_obras_mensal = obras_cenario[
                ["mes", "variacao_resultado"]
            ].copy()
            meses_no_periodo = (
                obras_cenario["mes"] <= mes_referencia
                if modo_periodo == "Acumulado até o mês"
                else obras_cenario["mes"] == mes_referencia
            )
            obras_periodo = obras_cenario[meses_no_periodo]
            total_original = float(obras_periodo["orcado_original"].sum())
            total_simulado = float(obras_periodo["orcado_simulado"].sum())
            diferenca_cenario = total_simulado - total_original

            st.subheader("Impacto do cenário — Obras, Empreendimento B")
            st.caption(
                f"O valor integral de cada "
                f"mês é deslocado em {meses_deslocamento} meses; "
                f"parcelas com destino após dezembro de {ANO} são ignoradas. "
                "O gráfico apresenta o ano completo."
            )
            metricas_obras = st.columns(3)
            metricas_obras[0].metric(
                "Orçamento original no período",
                formatar_moeda(total_original),
            )
            metricas_obras[1].metric(
                "Orçamento simulado no período",
                formatar_moeda(total_simulado),
            )
            metricas_obras[2].metric(
                "Variação das despesas no período",
                formatar_moeda(diferenca_cenario),
                help=(
                    "Diferença entre as despesas simuladas e as originais "
                    "para a conta selecionada."
                ),
            )
            st.caption(
                "Variação positiva indica aumento de despesas no período; "
                "variação negativa indica redução."
            )

            fig_obras = go.Figure()
            fig_obras.add_trace(
                go.Bar(
                    x=obras_cenario["mes_label"],
                    y=obras_cenario["orcado_original"],
                    name="Orçamento original",
                    marker_color=COR_NEUTRO,
                )
            )
            fig_obras.add_trace(
                go.Bar(
                    x=obras_cenario["mes_label"],
                    y=obras_cenario["orcado_simulado"],
                    name="Orçamento simulado",
                    marker_color=COR_ORCADO,
                )
            )
            fig_obras.update_layout(
                title="Serviços Terceirizados e Empreiteiros — Empreendimento B",
                barmode="group",
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="right",
                    x=1,
                ),
                yaxis=dict(tickprefix="R$ ", tickformat=",.0f"),
            )
            st.plotly_chart(fig_obras, width="stretch", theme="streamlit")
            st.caption(
                "A simulação não altera os dados-base."
            )

    def somar_indicador(nome: str, coluna: str = "orcado") -> float:
        valores = df_periodo.loc[df_periodo["indicador"] == nome, coluna]
        return float(valores.sum())


    def valor_ultimo_mes(nome: str, coluna: str = "orcado") -> float:
        valores = df_periodo[
            (df_periodo["indicador"] == nome)
            & (df_periodo["mes"] == max(meses_selecionados))
        ][coluna]
        return float(valores.iloc[-1]) if not valores.empty else 0.0

    mascara_impacto_periodo = (
        impacto_obras_mensal["mes"] <= mes_referencia
        if modo_periodo == "Acumulado até o mês"
        else impacto_obras_mensal["mes"] == mes_referencia
    )
    impacto_obras_periodo = (
        float(
            impacto_obras_mensal.loc[
                mascara_impacto_periodo,
                "variacao_resultado",
            ].sum()
        )
        if cenario_obras_aplicado
        else 0.0
    )
    variacao_receita_mensal = variacao_vendas_mensal.copy()
    cenario_receita_aplicado = cenario_vendas_aplicado
    mascara_receita_periodo = (
        variacao_receita_mensal["mes"] <= mes_referencia
        if modo_periodo == "Acumulado até o mês"
        else variacao_receita_mensal["mes"] == mes_referencia
    )
    impacto_receita_periodo = (
        float(
            variacao_receita_mensal.loc[
                mascara_receita_periodo,
                "variacao_receita",
            ].sum()
        )
        if cenario_receita_aplicado
        else 0.0
    )
    impacto_resultado_periodo = (
        impacto_obras_periodo
        + impacto_receita_periodo
    )
    impacto_saldo_final = float(
        impacto_obras_mensal.loc[
            impacto_obras_mensal["mes"] <= mes_referencia,
            "variacao_resultado",
        ].sum()
        + variacao_receita_mensal.loc[
            variacao_receita_mensal["mes"] <= mes_referencia,
            "variacao_receita",
        ].sum()
    )
    impacto_cenarios_mensal = impacto_obras_mensal.rename(
        columns={"variacao_resultado": "variacao_resultado_obras"}
    ).merge(
        variacao_receita_mensal[["mes", "variacao_receita"]],
        on="mes",
        how="left",
    )
    impacto_cenarios_mensal["variacao_resultado_obras"] = (
        impacto_cenarios_mensal["variacao_resultado_obras"].fillna(0.0)
    )
    impacto_cenarios_mensal["variacao_receita"] = (
        impacto_cenarios_mensal["variacao_receita"].fillna(0.0)
    )
    impacto_cenarios_mensal["variacao_resultado_total"] = (
        impacto_cenarios_mensal["variacao_resultado_obras"]
        + impacto_cenarios_mensal["variacao_receita"]
    )

    receita_liquida_periodo = somar_indicador("Receita operacional líquida")
    ebitda_periodo = somar_indicador("EBITDA")
    margem_ebitda = (
        ebitda_periodo / receita_liquida_periodo * 100
        if receita_liquida_periodo != 0
        else None
    )
    margem_ebitda_simulada = None
    variacao_margem_ebitda = None
    if cenario_obras_aplicado or cenario_receita_aplicado:
        receita_liquida_simulada = receita_liquida_periodo + impacto_receita_periodo
        ebitda_simulado = ebitda_periodo + impacto_resultado_periodo
        if receita_liquida_simulada != 0:
            margem_ebitda_simulada = (
                ebitda_simulado / receita_liquida_simulada * 100
            )
        if margem_ebitda is not None and margem_ebitda_simulada is not None:
            variacao_margem_ebitda = margem_ebitda_simulada - margem_ebitda

    st.subheader("Resumo do período")
    if (
        cenario_obras_aplicado
        or cenario_receita_aplicado
    ):
        st.caption(
            "Os valores originais são mantidos como referência; os cards "
            "simulados abaixo mostram os impactos dos cenários ativos. "
            "A variação de receita é propagada integralmente para os resultados "
            "e o caixa."
        )
    kpis = [
        (
            "Receita bruta",
            somar_indicador("Receita operacional bruta"),
            "Valor total arrecadado com as vendas, curva de vendas e administração de carteira.",
            False,
            impacto_receita_periodo if cenario_receita_aplicado else None,
        ),
        (
            "Receita líquida",
            somar_indicador("Receita operacional líquida"),
            "Faturamento após descontos de impostos diretos, devoluções e cancelamentos.",
            False,
            impacto_receita_periodo if cenario_receita_aplicado else None,
        ),
        (
            "Margem EBITDA (%)",
            margem_ebitda,
            "Parcela da receita líquida que se converte em resultado operacional antes de juros, impostos, depreciação e amortização.",
            False,
            variacao_margem_ebitda,
        ),
        (
            "EBITDA",
            somar_indicador("EBITDA"),
            "Lucro Operacional, antes de juros, impostos, amortização e depreciação.",
            False,
            impacto_resultado_periodo
            if (
                cenario_obras_aplicado
                or cenario_receita_aplicado
            )
            else None,
        ),
        (
            "Lucro líquido",
            somar_indicador("Lucro líquido"),
            "Resultado Financeiro Real após o pagamento de absolutamente todas as despesas.",
            True,
            impacto_resultado_periodo
            if (
                cenario_obras_aplicado
                or cenario_receita_aplicado
            )
            else None,
        ),
        (
            "Saldo final projetado",
            valor_ultimo_mes("Saldo acumulado"),
            "Estimativa do dinheiro disponível em caixa ao término do período.",
            True,
            impacto_saldo_final
            if (
                cenario_obras_aplicado
                or cenario_receita_aplicado
            )
            else None,
        ),
    ]
    for inicio in (0, 3):
        colunas_kpi = st.columns(3)
        for coluna, (titulo, valor, ajuda, destaque, variacao) in zip(
            colunas_kpi,
            kpis[inicio : inicio + 3],
        ):
            percentual = titulo == "Margem EBITDA (%)"
            chave = None
            if destaque:
                chave = (
                    "kpi-lucro-liquido"
                    if titulo == "Lucro líquido"
                    else "kpi-saldo-final"
                )
            with coluna.container(key=chave, border=True):
                st.metric(
                    f"{titulo} (original)"
                    if variacao is not None
                    else titulo,
                    formatar_percentual(valor)
                    if percentual
                    else formatar_moeda(valor),
                    help=ajuda,
                )
                if variacao is not None:
                    st.metric(
                        "Simulado",
                        formatar_percentual(valor + variacao)
                        if percentual and valor is not None
                        else formatar_moeda(valor + variacao),
                        delta=formatar_variacao_percentual(variacao)
                        if percentual
                        else formatar_variacao_moeda(variacao),
                        delta_color="off",
                        help=(
                            "Variação frente ao valor original considerando "
                            "os cenários ativos."
                        ),
                    )

    st.divider()
    st.subheader("Evolução mensal consolidada")
    col_receita = st.container()

    receita = df_periodo[
        df_periodo["indicador"] == "Receita operacional líquida"
    ].sort_values("mes")
    receita = receita.merge(
        variacao_receita_mensal[["mes", "variacao_receita"]],
        on="mes",
        how="left",
    )
    receita["variacao_receita"] = receita["variacao_receita"].fillna(0.0)
    receita["orcado_simulado"] = receita["orcado"] + receita["variacao_receita"]
    despesas_mensais = (
        df_detalhe[
            df_detalhe["mes"].isin(meses_selecionados)
            & df_detalhe["codigo"].str.startswith("2.", na=False)
        ]
        .assign(despesas=lambda dados: dados["orcado"].abs())
        .groupby(["mes", "mes_label"], as_index=False)["despesas"]
        .sum()
    )
    receita = receita.merge(
        despesas_mensais[["mes", "despesas"]],
        on="mes",
        how="left",
    )
    receita["despesas"] = receita["despesas"].fillna(0.0)
    fig_receita = go.Figure()
    fig_receita.add_trace(
        go.Bar(
            x=receita["mes_label"],
            y=receita["orcado"],
            name="Receitas",
            marker_color=COR_ORCADO,
        )
    )
    fig_receita.add_trace(
        go.Bar(
            x=receita["mes_label"],
            y=receita["despesas"],
            name="Despesas",
            marker_color=COR_NEGATIVO,
        )
    )
    if cenario_receita_aplicado:
        fig_receita.add_trace(
            go.Bar(
                x=receita["mes_label"],
                y=receita["orcado_simulado"],
                name="Receitas simuladas",
                marker_color=COR_POSITIVO_SIMULADO,
            )
        )
    fig_receita.update_layout(
        title=(
            "Receitas e Despesas — original x simulado"
            if cenario_receita_aplicado
            else "Receitas e Despesas"
        ),
        barmode="group",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        yaxis=dict(tickprefix="R$ ", tickformat=",.0f"),
    )
    with col_receita:
        st.plotly_chart(fig_receita, width="stretch", theme="streamlit")
    st.subheader("Principais receitas e despesas")
    itens_periodo = df_detalhe[
        df_detalhe["mes"].isin(meses_selecionados)
    ].copy()
    itens_periodo["natureza"] = np.where(
        itens_periodo["codigo"].str.startswith("2.", na=False),
        "Despesas",
        "Receitas",
    )
    itens_periodo["valor_original"] = itens_periodo["orcado"].abs()
    valores_por_conta_mes = (
        itens_periodo.groupby(
            ["mes", "natureza", "conta"],
            as_index=False,
        )["valor_original"]
        .sum()
    )

    variacoes_por_conta: list[pd.DataFrame] = []
    if cenario_vendas_aplicado:
        variacoes_por_conta.append(
            vendas_empreendimento_a.assign(
                natureza="Receitas",
                variacao=lambda dados: (
                    dados["orcado"] * percentual_vendas
                ),
            )[["mes", "natureza", "conta", "variacao"]]
        )
    if cenario_obras_aplicado:
        variacoes_por_conta.append(
            obras_cenario.assign(
                natureza="Despesas",
                conta=obras_linha["conta"].iloc[0],
                variacao=(
                    obras_cenario["orcado_simulado"]
                    - obras_cenario["orcado_original"]
                ),
            )[["mes", "natureza", "conta", "variacao"]]
        )

    if variacoes_por_conta:
        variacoes_agregadas = (
            pd.concat(variacoes_por_conta, ignore_index=True)
            .groupby(["mes", "natureza", "conta"], as_index=False)["variacao"]
            .sum()
        )
        valores_por_conta_mes = valores_por_conta_mes.merge(
            variacoes_agregadas,
            on=["mes", "natureza", "conta"],
            how="left",
        )
    else:
        valores_por_conta_mes["variacao"] = 0.0
    valores_por_conta_mes["variacao"] = (
        valores_por_conta_mes["variacao"].fillna(0.0)
    )
    valores_por_conta_mes["valor_simulado"] = (
        valores_por_conta_mes["valor_original"]
        + valores_por_conta_mes["variacao"]
    )
    valores_por_conta = (
        valores_por_conta_mes.groupby(
            ["natureza", "conta"],
            as_index=False,
        )[["valor_original", "valor_simulado"]]
        .sum()
    )
    valores_por_conta = valores_por_conta[
        (valores_por_conta["valor_original"] != 0)
        | (valores_por_conta["valor_simulado"] != 0)
    ]
    coluna_despesas = (
        "valor_simulado"
        if cenario_obras_aplicado
        else "valor_original"
    )
    receitas_analiticas = itens_periodo[
        itens_periodo["natureza"] == "Receitas"
    ].copy()
    for coluna in ("descricao_empreendimento", "observacao"):
        receitas_analiticas[coluna] = (
            receitas_analiticas[coluna].fillna("").str.strip()
        )
    receitas_por_categoria = receitas_analiticas.groupby(
        "descricao_empreendimento",
        as_index=False,
    )["valor_original"].sum()
    observacoes_por_descricao = (
        receitas_analiticas.groupby("descricao_empreendimento")["observacao"]
        .agg(
            lambda observacoes: " | ".join(
                sorted({observacao for observacao in observacoes if observacao})
            )
        )
        .rename("observacoes")
        .reset_index()
    )
    receitas_por_categoria = receitas_por_categoria.merge(
        observacoes_por_descricao,
        on="descricao_empreendimento",
        how="left",
    )
    variacoes_receitas_por_categoria: list[pd.DataFrame] = []
    if cenario_vendas_aplicado:
        variacoes_receitas_por_categoria.append(
            vendas_empreendimento_a[
                vendas_empreendimento_a["mes"].isin(meses_selecionados)
            ].assign(
                descricao_empreendimento=lambda dados: (
                    dados["descricao_empreendimento"].fillna("").str.strip()
                ),
                variacao=lambda dados: dados["orcado"] * percentual_vendas,
            )[["descricao_empreendimento", "variacao"]]
        )
    if variacoes_receitas_por_categoria:
        variacoes_receitas_agregadas = (
            pd.concat(variacoes_receitas_por_categoria, ignore_index=True)
            .groupby("descricao_empreendimento", as_index=False)["variacao"]
            .sum()
        )
        receitas_por_categoria = receitas_por_categoria.merge(
            variacoes_receitas_agregadas,
            on="descricao_empreendimento",
            how="left",
        )
    else:
        receitas_por_categoria["variacao"] = 0.0
    receitas_por_categoria["variacao"] = (
        receitas_por_categoria["variacao"].fillna(0.0)
    )
    receitas_por_categoria["valor_simulado"] = (
        receitas_por_categoria["valor_original"]
        + receitas_por_categoria["variacao"]
    )
    rotulos_receitas: dict[str, str] = {}  # nomes sintéticos já são limpos
    receitas_por_categoria["rotulo"] = receitas_por_categoria[
        "descricao_empreendimento"
    ].replace(rotulos_receitas).where(
        receitas_por_categoria["descricao_empreendimento"].ne(""),
        "Sem descrição de empreendimento",
    )
    receitas_por_categoria["observacoes"] = receitas_por_categoria[
        "observacoes"
    ].where(
        receitas_por_categoria["observacoes"].ne(""),
        "Sem observações",
    )
    coluna_receitas = (
        "valor_simulado" if cenario_receita_aplicado else "valor_original"
    )
    receitas_principais = receitas_por_categoria[
        receitas_por_categoria[coluna_receitas] > 0
    ].nlargest(10, coluna_receitas).copy()
    despesas_principais = valores_por_conta[
        (valores_por_conta["natureza"] == "Despesas")
        & (valores_por_conta[coluna_despesas] > 0)
    ].nlargest(10, coluna_despesas).copy()
    despesas_principais["rotulo"] = despesas_principais["conta"]

    col_pizza, col_barras = st.columns(2)
    with col_pizza:
        if receitas_principais.empty:
            st.caption("Não há receitas no período selecionado.")
        else:
            fig_receitas_principais = go.Figure(
                go.Bar(
                    x=receitas_principais[coluna_receitas],
                    y=receitas_principais["rotulo"],
                    orientation="h",
                    marker_color=COR_ORCADO,
                )
            )
            fig_receitas_principais.update_layout(
                title="10 maiores receitas",
                height=max(500, len(receitas_principais) * 32),
                yaxis=dict(autorange="reversed"),
                xaxis=dict(tickprefix="R$ ", tickformat=",.0f"),
            )
            st.plotly_chart(
                fig_receitas_principais,
                width="stretch",
                theme="streamlit",
            )

    with col_barras:
        if despesas_principais.empty:
            st.caption("Não há despesas no período selecionado.")
        else:
            fig_principais = go.Figure()
            fig_principais.add_trace(
                go.Bar(
                    x=despesas_principais["valor_original"],
                    y=despesas_principais["rotulo"],
                    name="Orçado original",
                    orientation="h",
                    marker_color=COR_NEGATIVO,
                )
            )
            fig_principais.update_layout(
                title="10 maiores despesas",
                height=max(500, len(despesas_principais) * 32),
                yaxis=dict(autorange="reversed"),
                xaxis=dict(tickprefix="R$ ", tickformat=",.0f"),
            )
            st.plotly_chart(
                fig_principais,
                width="stretch",
                theme="streamlit",
            )

    st.subheader("Projeção de caixa consolidada")
    saldo_mensal = (
        df_periodo[df_periodo["indicador"] == "Saldo final"]
        .sort_values("mes")
        .merge(
            impacto_cenarios_mensal[["mes", "variacao_resultado_total"]],
            on="mes",
            how="left",
        )
    )
    saldo_acumulado = df_periodo[
        df_periodo["indicador"] == "Saldo acumulado"
    ].sort_values("mes")
    impacto_acumulado_mensal = impacto_cenarios_mensal.copy()
    impacto_acumulado_mensal["impacto_acumulado"] = (
        impacto_acumulado_mensal["variacao_resultado_total"].cumsum()
    )
    saldo_acumulado = saldo_acumulado.merge(
        impacto_acumulado_mensal[["mes", "impacto_acumulado"]],
        on="mes",
        how="left",
    )

    fig_caixa = make_subplots(specs=[[{"secondary_y": True}]])
    fig_caixa.add_trace(
        go.Bar(
            x=saldo_mensal["mes_label"],
            y=saldo_mensal["orcado"],
            name="Variação mensal original",
            marker_color=cores_por_sinal(saldo_mensal["orcado"]),
        ),
        secondary_y=False,
    )
    fig_caixa.add_trace(
        go.Scatter(
            x=saldo_acumulado["mes_label"],
            y=saldo_acumulado["orcado"],
            name="Saldo acumulado original",
            mode="lines+markers",
            line=dict(color=COR_SALDO_ACUMULADO, width=2),
        ),
        secondary_y=True,
    )
    if (
        cenario_obras_aplicado
        or cenario_receita_aplicado
    ):
        fig_caixa.add_trace(
            go.Bar(
                x=saldo_mensal["mes_label"],
                y=saldo_mensal["orcado"]
                + saldo_mensal["variacao_resultado_total"],
                name="Variação mensal simulada",
                marker_color=cores_simuladas_por_sinal(
                    saldo_mensal["orcado"]
                    + saldo_mensal["variacao_resultado_total"]
                ),
            ),
            secondary_y=False,
        )
        fig_caixa.add_trace(
            go.Scatter(
                x=saldo_acumulado["mes_label"],
                y=saldo_acumulado["orcado"]
                + saldo_acumulado["impacto_acumulado"],
                name="Saldo acumulado simulado",
                mode="lines+markers",
                line=dict(color=COR_POSITIVO, width=2, dash="dash"),
            ),
            secondary_y=True,
        )
    fig_caixa.update_layout(
        title="Projeção de caixa consolidada (Exposição do Caixa)",
        barmode=(
            "group"
            if (
                cenario_obras_aplicado
                or cenario_receita_aplicado
            )
            else "relative"
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
        ),
    )
    fig_caixa.update_yaxes(
        tickprefix="R$ ",
        tickformat=",.0f",
        secondary_y=False,
        title_text="Variação mensal",
    )
    fig_caixa.update_yaxes(
        tickprefix="R$ ",
        tickformat=",.0f",
        secondary_y=True,
        title_text="Saldo acumulado",
    )
    st.plotly_chart(fig_caixa, width="stretch", theme="streamlit")

with aba_andamento:
    st.subheader("Acompanhamento do orçamento anual (Orçado x Realizado)")
    st.caption(
        "Compare orçamento e realizado por departamento e conta, no mês ou "
        "acumulados desde janeiro."
    )

    (
        col_filtro_departamento,
        col_filtro_natureza,
        col_filtro_periodo,
        col_filtro_mes,
    ) = st.columns(4)
    departamentos_andamento = sorted(
        df_detalhe["departamento"].dropna().unique().tolist()
    )
    departamentos_andamento_selecionados = col_filtro_departamento.multiselect(
        "Departamento",
        options=departamentos_andamento,
        default=departamentos_andamento,
        key="andamento_departamentos",
    )
    natureza = col_filtro_natureza.selectbox(
        "Grupo de contas",
        options=["Despesas", "Receitas e outras contas"],
        key="andamento_natureza",
    )
    modo_periodo = col_filtro_periodo.selectbox(
        "Período",
        options=["Acumulado até o mês", "Somente um mês"],
        key="andamento_modo_periodo",
    )

    despesas = natureza == "Despesas"
    df_base_andamento = df_detalhe[
        df_detalhe["departamento"].isin(departamentos_andamento_selecionados)
    ].copy()
    mascara_despesa = df_base_andamento["codigo"].str.startswith("2.")
    df_base_andamento = df_base_andamento[
        mascara_despesa if despesas else ~mascara_despesa
    ].copy()

    meses_andamento = (
        df_indicadores[["mes", "mes_label"]]
        .drop_duplicates()
        .sort_values("mes")
        .reset_index(drop=True)
    )
    meses_com_realizado = df_base_andamento.loc[
        df_base_andamento["realizado"] != 0,
        "mes",
    ]
    mes_referencia_padrao = (
        meses_com_realizado.max()
        if not meses_com_realizado.empty
        else meses_andamento["mes"].max()
    )
    rotulos_andamento = meses_andamento["mes_label"].tolist()
    indice_padrao = meses_andamento.index[
        meses_andamento["mes"] == mes_referencia_padrao
    ][0]
    mes_referencia_label = col_filtro_mes.selectbox(
        "Mês de referência" if modo_periodo == "Acumulado até o mês" else "Mês",
        options=rotulos_andamento,
        index=int(indice_padrao),
        key="andamento_mes_referencia",
    )
    mes_referencia = meses_andamento.loc[
        meses_andamento["mes_label"] == mes_referencia_label,
        "mes",
    ].iloc[0]

    contas_andamento = sorted(df_base_andamento["conta"].unique().tolist())
    contas_andamento_selecionadas = st.multiselect(
        "Contas (opcional)",
        options=contas_andamento,
        default=[],
        key="andamento_contas",
        placeholder="Todas as contas",
        help="Pesquise pelo nome da conta; sem seleção, todas são incluídas.",
    )
    if contas_andamento_selecionadas:
        df_base_andamento = df_base_andamento[
            df_base_andamento["conta"].isin(contas_andamento_selecionadas)
        ].copy()

    mascara_periodo = (
        df_base_andamento["mes"] <= mes_referencia
        if modo_periodo == "Acumulado até o mês"
        else df_base_andamento["mes"] == mes_referencia
    )
    df_acompanhamento = df_base_andamento[mascara_periodo].copy()

    if df_acompanhamento.empty:
        st.info("Não há contas para os filtros selecionados.")
    else:
        df_acompanhamento["orcado_comparavel"] = np.where(
            despesas,
            df_acompanhamento["orcado"].abs(),
            df_acompanhamento["orcado"],
        )
        df_acompanhamento["realizado_comparavel"] = np.where(
            despesas,
            df_acompanhamento["realizado"].abs(),
            df_acompanhamento["realizado"],
        )
        df_acompanhamento["saldo_orcamentario"] = (
            df_acompanhamento["orcado_comparavel"]
            - df_acompanhamento["realizado_comparavel"]
            if despesas
            else df_acompanhamento["realizado_comparavel"]
            - df_acompanhamento["orcado_comparavel"]
        )

        orcado_acumulado = float(
            df_acompanhamento["orcado_comparavel"].sum()
        )
        realizado_acumulado = float(
            df_acompanhamento["realizado_comparavel"].sum()
        )
        saldo_acumulado = float(
            df_acompanhamento["saldo_orcamentario"].sum()
        )
        atingimento_acumulado = (
            f"{realizado_acumulado / orcado_acumulado * 100:.1f}%"
            if realizado_acumulado != 0 and orcado_acumulado != 0
            else "—"
        )
        periodo_sufixo = (
            "acumulado"
            if modo_periodo == "Acumulado até o mês"
            else "no mês"
        )

        st.caption(
            '''
            Saldo positivo: despesas abaixo ou receitas acima do orçamento (cenário favorável).  
            Saldo negativo: despesas acima ou receitas abaixo (cenário desfavorável).  
            No gráfico, azul indica resultado favorável e vermelho, desfavorável.
            '''
        )
        metricas_andamento = st.columns(4)
        metricas_andamento[0].metric(
            f"Orçado {periodo_sufixo}",
            formatar_moeda(orcado_acumulado),
        )
        metricas_andamento[1].metric(
            f"Realizado {periodo_sufixo}",
            formatar_moeda(realizado_acumulado),
        )
        metricas_andamento[2].metric(
            f"Orçado x Realizado {periodo_sufixo}",
            formatar_moeda(saldo_acumulado),
        )
        metricas_andamento[3].metric(
            f"Percentual {periodo_sufixo}",
            atingimento_acumulado,
        )

        mensal_andamento = (
            df_acompanhamento.groupby(["mes", "mes_label"], as_index=False)
            .agg(
                orcado=("orcado_comparavel", "sum"),
                realizado=("realizado_comparavel", "sum"),
                saldo_orcamentario=("saldo_orcamentario", "sum"),
            )
            .sort_values("mes")
        )
        mensal_andamento["cores_realizado"] = cores_por_sinal(
            mensal_andamento["saldo_orcamentario"]
        )
        fig_andamento = go.Figure()
        fig_andamento.add_trace(
            go.Bar(
                x=mensal_andamento["mes_label"],
                y=mensal_andamento["orcado"],
                name="Orçado",
                marker_color=COR_ORCADO,
            )
        )
        fig_andamento.add_trace(
            go.Bar(
                x=mensal_andamento["mes_label"],
                y=mensal_andamento["realizado"],
                name="Realizado",
                marker_color=mensal_andamento["cores_realizado"],
            )
        )
        fig_andamento.update_layout(
            title=f"{natureza}: orçado x realizado por mês",
            barmode="group",
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
            ),
            yaxis=dict(tickprefix="R$ ", tickformat=",.0f"),
        )
        st.plotly_chart(fig_andamento, width="stretch", theme="streamlit")

        colunas_detalhe_analitico = [
            "departamento",
            "empresa",
            "codigo_empreendimento",
            "descricao_empreendimento",
            "codigo",
            "conta",
            "observacao",
        ]
        contas_acumuladas = (
            df_acompanhamento.groupby(
                colunas_detalhe_analitico,
                as_index=False,
                dropna=False,
            )
            .agg(
                orcado=("orcado_comparavel", "sum"),
                realizado=("realizado_comparavel", "sum"),
                saldo_orcamentario=("saldo_orcamentario", "sum"),
            )
        )
        contas_acumuladas["situação"] = np.select(
            [
                contas_acumuladas["saldo_orcamentario"] > 0.01,
                contas_acumuladas["saldo_orcamentario"] < -0.01,
            ],
            [
                (
                    "↓ orçamento (favorável)"
                    if despesas
                    else "↑ orçamento (favorável)"
                ),
                (
                    "↑ orçamento (desfavorável)"
                    if despesas
                    else "↓ orçamento (desfavorável)"
                ),
            ],
            default="Dentro do orçamento",
        )
        contas_acumuladas["atingimento_pct"] = np.where(
            contas_acumuladas["orcado"] != 0,
            contas_acumuladas["realizado"]
            / contas_acumuladas["orcado"]
            * 100,
            0.0,
        )
        contas_acumuladas = contas_acumuladas.sort_values(
            "saldo_orcamentario",
            key=lambda valores: valores.abs(),
            ascending=False,
        )

        st.subheader(
            "Acompanhamento acumulado por conta"
            if modo_periodo == "Acumulado até o mês"
            else f"Acompanhamento de {mes_referencia_label} por conta"
        )
        st.dataframe(
            contas_acumuladas,
            width="stretch",
            hide_index=True,
            column_order=[
                "departamento",
                "descricao_empreendimento",
                "conta",
                "orcado",
                "observacao",
                "realizado",
                "saldo_orcamentario",
                "atingimento_pct",
                "situação",
            ],
            column_config={
                "departamento": "Departamento",
                "empresa": None,
                "codigo_empreendimento": None,
                "descricao_empreendimento": "Descrição empreendimento",
                "codigo": None,
                "conta": "Conta",
                "observacao": "Observações",
                "orcado": st.column_config.NumberColumn(
                    f"Orçado {periodo_sufixo}",
                    format="R$ %,.2f",
                ),
                "realizado": st.column_config.NumberColumn(
                    f"Realizado {periodo_sufixo}",
                    format="R$ %,.2f",
                ),
                "saldo_orcamentario": st.column_config.NumberColumn(
                    "Orçado x Realizado",
                    format="R$ %,.2f",
                ),
                "situação": "Situação",
                "atingimento_pct": st.column_config.NumberColumn(
                    "Percentual",
                    format="%.1f%%",
                ),
            },
        )

        mensal_por_conta = (
            df_acompanhamento.groupby(
                [
                    *colunas_detalhe_analitico,
                    "mes",
                    "mes_label",
                ],
                as_index=False,
                dropna=False,
            )
            .agg(
                orcado=("orcado_comparavel", "sum"),
                realizado=("realizado_comparavel", "sum"),
                saldo_orcamentario=("saldo_orcamentario", "sum"),
            )
            .sort_values(["departamento", "conta", "mes"])
        )
        st.subheader(
            "Detalhamento mensal por departamento e conta"
            if modo_periodo == "Acumulado até o mês"
            else f"Detalhamento de {mes_referencia_label} por departamento e conta"
        )
        st.dataframe(
            mensal_por_conta,
            width="stretch",
            hide_index=True,
            column_order=[
                "departamento",
                "descricao_empreendimento",
                "conta",
                "orcado",
                "observacao",
                "realizado",
                "saldo_orcamentario",
                "mes_label",
            ],
            column_config={
                "departamento": "Departamento",
                "empresa": None,
                "codigo_empreendimento": None,
                "descricao_empreendimento": "Descrição empreendimento",
                "codigo": None,
                "conta": "Conta",
                "observacao": "Observações",
                "mes": None,
                "mes_label": "Mês",
                "orcado": st.column_config.NumberColumn(
                    "Orçado",
                    format="R$ %,.2f",
                ),
                "realizado": st.column_config.NumberColumn(
                    "Realizado",
                    format="R$ %,.2f",
                ),
                "saldo_orcamentario": st.column_config.NumberColumn(
                    "Orçado x Realizado",
                    format="R$ %,.2f",
                ),
            },
        )
        st.download_button(
            "Baixar acompanhamento mensal (CSV)",
            data=mensal_por_conta.to_csv(index=False).encode("utf-8-sig"),
            file_name="acompanhamento_orcamento_demo.csv",
            mime="text/csv",
            key="download_acompanhamento",
        )
        st.caption(
            f"Dados sintéticos do exercício {ANO}, gerados com semente fixa "
            f"(seed={SEMENTE}); realizado fictício até outubro."
        )
#