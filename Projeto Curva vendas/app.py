"""Simulador de curva de vendas e viabilidade de lançamento — DEMO com dados sintéticos."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from finance import (
    Premissas,
    construir_fluxo,
    payback,
    resumo_anual,
    taxa_mensal,
    tir_anual,
    vpl,
)
from model import (
    COLUNAS_VENDAS,
    HORIZONTE_CURTO,
    HORIZONTE_MAX,
    PERIODOS,
    calcular_recebimentos,
    completar_horizonte,
    distribuir_lotes_por_pagamento,
    preparar_dados,
    projetar_lancamento,
    valor_contratado_por_mes,
)
from synthetic_data import historico_sintetico

st.set_page_config(page_title="Simulador de Lançamento — Demo", layout="wide")


def moeda(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def moeda_mi(valor: float) -> str:
    return f"R$ {valor / 1e6:,.1f} mi".replace(",", "X").replace(".", ",").replace("X", ".")


@st.cache_data
def carregar_dados() -> dict:
    return preparar_dados(historico_sintetico())


st.title("📊 Simulador de Curva de Vendas e Viabilidade de Lançamento")
st.info(
    "Demonstração com **dados sintéticos** (empreendimentos, lotes, preços e custos "
    "fictícios). A metodologia e o código são reais; os números de negócio são simulados."
)

dados = carregar_dados()

# --- BARRA LATERAL: CENÁRIOS ---
st.sidebar.header("🎛️ Painel de Cenários")
st.sidebar.markdown("Simule cenários comerciais mudando o ritmo de vendas projetado.")

fator_cenario = st.sidebar.slider(
    "Ajuste de Demanda (Vendas %)",
    min_value=-50, max_value=50, value=0, step=5, format="%d%%",
)
multiplicador = 1 + fator_cenario / 100

st.sidebar.markdown("---")
st.sidebar.subheader("🎛️ Perfil de Formas de Pagamento")

col_desconto_ativo, col_pct_desconto = st.sidebar.columns([1.5, 1])
with col_desconto_ativo:
    aplicar_desconto_a_vista = st.checkbox("Aplicar desconto")
with col_pct_desconto:
    pct_desconto_a_vista = st.selectbox(
        "Desconto (%)",
        options=[5, 10, 15, 20],
        index=1,
        format_func=lambda percentual: f"{percentual}%",
        disabled=not aplicar_desconto_a_vista,
    )
desconto = pct_desconto_a_vista if aplicar_desconto_a_vista else 0
if aplicar_desconto_a_vista:
    st.sidebar.caption(f"Desconto de {desconto}% aplicado somente às vendas à vista.")

pct_a_vista = st.sidebar.slider(
    "Vendas À Vista (%)", min_value=0, max_value=100, value=20, step=5, format="%d%%"
)
resto_disponivel = 100 - pct_a_vista
if resto_disponivel > 0:
    pct_35x = st.sidebar.slider(
        "Entrada 10% + 35x (%)",
        min_value=0, max_value=resto_disponivel,
        value=min(40, resto_disponivel), step=5, format="%d%%",
    )
else:
    # Com 100% à vista não sobra saldo para parcelar (um slider com min = max é inválido).
    pct_35x = 0
    st.sidebar.caption("Entrada 10% + 35x: 0% (todo o saldo já está à vista).")
pct_160x = 100 - pct_a_vista - pct_35x
st.sidebar.caption(f"**Entrada 10% + 160x** ({pct_160x})%")
st.sidebar.caption(
    "A entrada é recebida no mês da venda; o saldo é dividido em parcelas "
    "mensais iguais, com início no mês seguinte."
)

st.sidebar.markdown("---")
st.sidebar.subheader("💰 Precificação do Lote")
valor_lote = st.sidebar.slider(
    "Valor Médio do Lote (R$)",
    min_value=150000, max_value=600000, value=300000, step=5000, format="R$ %d",
)

st.sidebar.markdown("---")
st.sidebar.subheader("🏗️ Viabilidade")
horizonte = st.sidebar.slider(
    "Horizonte da projeção (meses)",
    min_value=HORIZONTE_CURTO, max_value=HORIZONTE_MAX, value=HORIZONTE_MAX,
    help=(
        f"O último recebimento possível ocorre no mês {HORIZONTE_MAX - 1} "
        "(venda no 7º período + 160 parcelas). Com 160 meses, as últimas "
        "parcelas dos contratos mais recentes ficam fora da análise."
    ),
)
taxa_desconto_anual = st.sidebar.slider(
    "Taxa de desconto (% a.a.)", min_value=6, max_value=30, value=12, step=1
)
with st.sidebar.expander("Premissas de custo (fictícias)"):
    terreno_mi = st.number_input("Terreno (R$ milhões)", 0.0, 200.0, 26.0, 1.0)
    infra_mi = st.number_input("Infraestrutura (R$ milhões)", 0.0, 300.0, 42.0, 1.0)
    prazo_obras = st.number_input("Prazo de obras (meses)", 1, 60, 24, 1)
    comissao_pct = st.number_input("Comissão de vendas (% do valor contratado)", 0.0, 15.0, 4.0, 0.5)
    marketing_pct = st.number_input("Marketing (% do valor contratado)", 0.0, 15.0, 2.0, 0.5)
    impostos_pct = st.number_input("Impostos (% dos recebimentos)", 0.0, 30.0, 6.0, 0.5)
    admin_mil = st.number_input("Administração (R$ mil/mês)", 0.0, 2000.0, 150.0, 10.0)
    admin_meses = st.number_input("Duração da administração (meses)", 1, 120, 36, 1)

premissas = Premissas(
    terreno=terreno_mi * 1e6,
    infraestrutura=infra_mi * 1e6,
    prazo_obras_meses=int(prazo_obras),
    comissao_pct=comissao_pct,
    marketing_pct=marketing_pct,
    impostos_pct=impostos_pct,
    administracao_mensal=admin_mil * 1e3,
    administracao_meses=int(admin_meses),
)

# --- PROJEÇÃO ---
projecao = projetar_lancamento(dados, multiplicador)
total_lotes = projecao["total_lotes"]
vendas_totais = projecao["vendas_totais"]
vendas_inc = projecao["vendas_incorporadora"]
vendas_ref = projecao["vendas_referencia"]
total_vendas_projetadas = sum(vendas_totais)

perfis = [
    distribuir_lotes_por_pagamento(lotes, pct_a_vista, pct_35x) for lotes in vendas_totais
]
lotes_a_vista_mes = [p[0] for p in perfis]
lotes_35x_mes = [p[1] for p in perfis]
lotes_160x_mes = [p[2] for p in perfis]

# Recebimentos nos 7 períodos de venda (visão de curto prazo)
receb_total = calcular_recebimentos(vendas_totais, pct_a_vista, pct_35x, valor_lote, desconto)
receb_inc = calcular_recebimentos(vendas_inc, pct_a_vista, pct_35x, valor_lote, desconto)
receb_ref = calcular_recebimentos(vendas_ref, pct_a_vista, pct_35x, valor_lote, desconto)

df_proj = pd.DataFrame(
    {
        "Mês": PERIODOS,
        "Lotes Totais": vendas_totais,
        "Recebimentos projetados": receb_total,
        f"Lotes À Vista ({pct_a_vista}%)": lotes_a_vista_mes,
        f"Lotes 35x ({pct_35x}%)": lotes_35x_mes,
        f"Lotes 160x ({pct_160x}%)": lotes_160x_mes,
        "Lotes Incorporadora": vendas_inc,
        "Recebimentos Incorporadora": receb_inc,
        "Curva de Referência": vendas_ref,
        "Recebimentos Curva de Referência": receb_ref,
    }
)
df_exibicao = df_proj.copy()
for coluna in df_exibicao.columns:
    if "Recebimentos" in coluna:
        df_exibicao[coluna] = df_exibicao[coluna].apply(moeda)

aba_vendas, aba_viabilidade = st.tabs(["📈 Curva de Vendas", "🏦 Viabilidade (VPL/TIR)"])

# =============================================================================
# ABA 1: CURVA DE VENDAS (7 PERÍODOS)
# =============================================================================
with aba_vendas:
    st.caption(
        "**Hipótese do modelo:** todo o estoque efetivo é vendido dentro dos 7 períodos. "
        "O ajuste de demanda altera o **ritmo** das vendas (quanto é vendido em cada "
        "período), não o volume total."
    )
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        c1.metric("Total Projetado", f"{total_vendas_projetadas} Lotes")
        c2.metric("Total Projetado Incorporadora", f"{sum(vendas_inc)} Lotes")
        pct_inc = (
            sum(vendas_inc) / total_vendas_projetadas * 100 if total_vendas_projetadas else 0
        )
        c3.metric("Percentual correspondente à Incorporadora", f"{pct_inc:.2f}%")

    st.write("")
    st.markdown("### Resumo do Perfil de Vendas")
    p1, p2, p3 = st.columns(3)
    p1.metric(f"À Vista ({pct_a_vista}%)", f"{sum(lotes_a_vista_mes)} Lotes")
    p2.metric(f"Entrada 10% + 35x ({pct_35x}%)", f"{sum(lotes_35x_mes)} Lotes")
    p3.metric(f"Entrada 10% + 160x ({pct_160x}%)", f"{sum(lotes_160x_mes)} Lotes")

    historicos = dados["historicos"]
    cores_hist = ["#aec7e8", "#ffbb78", "#98df8a", "#c5b0d5"]

    st.subheader("🔬 Desempenho de Vendas (% em Relação ao Total de Lotes)")
    st.markdown(
        "O gráfico compara o percentual do estoque efetivo vendido em cada período. "
        "O lançamento novo segue as participações históricas dos lançamentos anteriores."
    )
    fig_pct = go.Figure()
    for indice, (_, linha) in enumerate(historicos.iterrows()):
        fig_pct.add_trace(go.Scatter(
            x=PERIODOS,
            y=[float(linha[c]) / float(linha["Lotes efetivos"]) * 100 for c in COLUNAS_VENDAS],
            name=f"{linha['Empreendimento']}",
            mode="lines+markers",
            line=dict(dash="dash", color=cores_hist[indice % len(cores_hist)]),
        ))
    fig_pct.add_trace(go.Scatter(
        x=PERIODOS, y=[lotes / total_lotes * 100 for lotes in vendas_totais],
        name=f"{dados['novo']['Empreendimento']} (projeção)", mode="lines+markers",
        line=dict(width=4, color="#1f77b4"),
    ))
    fig_pct.add_trace(go.Scatter(
        x=PERIODOS, y=[lotes / total_lotes * 100 for lotes in vendas_ref],
        name="Curva de referência", mode="lines+markers",
        line=dict(dash="dash", width=4, color="red"),
    ))
    fig_pct.update_layout(
        xaxis_title="Período", yaxis_title="% Vendido no Mês",
        yaxis=dict(ticksuffix="%"), margin=dict(l=20, r=20, t=20, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig_pct, width="stretch")

    st.markdown("---")
    st.subheader("🔬 Desempenho de Vendas (Volume Absoluto em Lotes)")
    st.markdown("Quantidade de lotes vendidos por período, em valor absoluto.")
    fig_abs = go.Figure()
    for indice, (_, linha) in enumerate(historicos.iterrows()):
        fig_abs.add_trace(go.Scatter(
            x=PERIODOS, y=[int(linha[c]) for c in COLUNAS_VENDAS],
            name=f"{linha['Empreendimento']}", mode="lines+markers",
            line=dict(dash="dash", color=cores_hist[indice % len(cores_hist)]),
        ))
    fig_abs.add_trace(go.Scatter(
        x=PERIODOS, y=vendas_totais,
        name=f"{dados['novo']['Empreendimento']} (projeção)", mode="lines+markers",
        line=dict(width=4, color="#1f77b4"),
    ))
    fig_abs.add_trace(go.Scatter(
        x=PERIODOS, y=vendas_ref, name="Curva de referência", mode="lines+markers",
        line=dict(dash="dash", width=4, color="red"),
    ))
    fig_abs.update_layout(
        xaxis_title="Período", yaxis_title="Quantidade de Lotes Vendidos",
        yaxis=dict(ticksuffix=" un"), margin=dict(l=20, r=20, t=20, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig_abs, width="stretch")

    st.markdown("---")
    st.subheader(f"📋 Tabela de Projeção de Lotes ({dados['novo']['Empreendimento']})")
    st.markdown(
        "Volume projetado de unidades para o lançamento e mais 6 períodos, considerando o "
        "estoque efetivo. Os recebimentos desta tabela cobrem apenas os 7 períodos; a "
        "projeção de longo prazo está na aba **Viabilidade**."
    )
    st.dataframe(df_exibicao, hide_index=True, width="stretch")

    col_exportar, col_total = st.columns([3, 1])
    with col_exportar:
        st.download_button(
            "📥 Exportar Projeção de Lotes (CSV)",
            df_proj.to_csv(index=False).encode("utf-8"),
            "projecao_lotes_demo.csv",
            "text/csv",
        )
    with col_total:
        st.markdown(
            f"""
            <div style="border: 1px solid rgba(250, 250, 250, 0.2); border-radius: 0.5rem;
                        padding: 0.5rem 0.85rem; display: inline-block; min-width: 220px;">
                <div style="font-size: 0.75rem; color: rgba(250, 250, 250, 0.7); margin-bottom: 2px;">
                    Recebimentos da Incorporadora (7 períodos)
                </div>
                <div style="font-size: 1.25rem; font-weight: 600; line-height: 1.2;">
                    {moeda(sum(receb_inc))}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

# =============================================================================
# ABA 2: VIABILIDADE (HORIZONTE DE ATÉ 167 MESES)
# =============================================================================
with aba_viabilidade:
    lotes_longo = completar_horizonte(vendas_totais, horizonte)
    receb_longo = calcular_recebimentos(lotes_longo, pct_a_vista, pct_35x, valor_lote, desconto)
    vgv_longo = valor_contratado_por_mes(lotes_longo, pct_a_vista, pct_35x, valor_lote, desconto)
    fluxo = construir_fluxo(receb_longo, vgv_longo, premissas)
    i_mensal = taxa_mensal(taxa_desconto_anual)
    fluxo_liquido = fluxo["Fluxo líquido"].to_numpy()

    vpl_valor = vpl(fluxo_liquido, i_mensal)
    tir = tir_anual(fluxo_liquido)
    pb_simples = payback(fluxo_liquido)
    pb_descontado = payback(fluxo_liquido, i_mensal)
    exposicao = float(fluxo["Fluxo acumulado"].min())
    vgv_total = float(sum(vgv_longo))
    resultado_nominal = float(fluxo_liquido.sum())

    st.caption(
        f"Fluxo de caixa mensal do projeto (100% dos lotes) em **{horizonte} meses**, "
        "com todas as premissas de custo fictícias. O mês 0 é o mês do lançamento; "
        "o terreno é pago no mês 0 e a infraestrutura é diluída ao longo do prazo de obras."
    )

    def texto_prazo(meses):
        return "Não retorna" if meses is None else f"{meses} meses"

    def ajuda_prazo(meses):
        return "Não volta a zero dentro do horizonte." if meses is None else f"≈ {meses / 12:.1f} anos"

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("VPL", moeda_mi(vpl_valor), help="Valor presente líquido do fluxo, na taxa de desconto escolhida.")
    k2.metric(
        "TIR (a.a.)",
        "—" if tir is None else f"{tir * 100:.1f}%",
        help="Taxa interna de retorno anualizada do fluxo líquido.",
    )
    k3.metric("Payback simples", texto_prazo(pb_simples), help=ajuda_prazo(pb_simples))
    k4.metric("Payback descontado", texto_prazo(pb_descontado), help=ajuda_prazo(pb_descontado))
    k5, k6, k7, k8 = st.columns(4)
    k5.metric("Exposição máxima de caixa", moeda_mi(exposicao), help="Menor valor do fluxo acumulado.")
    k6.metric("VGV contratado", moeda_mi(vgv_total))
    k7.metric("Resultado nominal", moeda_mi(resultado_nominal))
    k8.metric("Margem sobre VGV", f"{resultado_nominal / vgv_total * 100:.1f}%" if vgv_total else "—")

    if horizonte < HORIZONTE_MAX:
        st.warning(
            f"Com horizonte de {horizonte} meses, parte das parcelas finais fica fora da "
            f"análise. Para o fluxo completo, use {HORIZONTE_MAX} meses."
        )

    # Gráfico 1: recebimentos x custos por mês
    st.subheader("Fluxo de caixa mensal")
    custos_cols = ["Terreno", "Infraestrutura", "Comissões", "Marketing", "Impostos", "Administração"]
    cores_custos = {
        "Terreno": "#8c564b", "Infraestrutura": "#d62728", "Comissões": "#ff9896",
        "Marketing": "#c49c94", "Impostos": "#9467bd", "Administração": "#7f7f7f",
    }
    fig_mensal = go.Figure()
    fig_mensal.add_trace(
        go.Bar(x=fluxo["Mês"], y=fluxo["Recebimentos"], name="Recebimentos", marker_color="#2ca02c")
    )
    for coluna in custos_cols:
        fig_mensal.add_trace(
            go.Bar(x=fluxo["Mês"], y=fluxo[coluna], name=coluna, marker_color=cores_custos[coluna])
        )
    fig_mensal.update_layout(
        barmode="relative", margin=dict(l=20, r=20, t=20, b=20),
        xaxis_title="Mês (0 = lançamento)", yaxis_title="R$ por mês",
        yaxis=dict(tickformat=",.0f"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig_mensal, width="stretch")

    # Gráfico 2: fluxo acumulado, com o ponto de payback
    st.subheader("Fluxo de caixa acumulado")
    fig_acumulado = go.Figure()
    fig_acumulado.add_trace(
        go.Scatter(
            x=fluxo["Mês"], y=fluxo["Fluxo acumulado"], name="Fluxo acumulado",
            mode="lines", line=dict(color="#00f2fe", width=3),
            fill="tozeroy", fillcolor="rgba(0, 242, 254, 0.12)",
        )
    )
    fig_acumulado.add_hline(y=0, line_dash="dot", line_color="rgba(250, 250, 250, 0.5)")
    if pb_simples is not None and pb_simples > 0:
        fig_acumulado.add_vline(
            x=pb_simples, line_dash="dash", line_color="#ffbb78",
            annotation_text=f"Payback: mês {pb_simples}", annotation_position="top left",
        )
    fig_acumulado.update_layout(
        margin=dict(l=20, r=20, t=30, b=20),
        xaxis_title="Mês (0 = lançamento)", yaxis_title="Acumulado (R$)",
        yaxis=dict(tickformat=",.0f"), showlegend=False,
    )
    st.plotly_chart(fig_acumulado, width="stretch")

    # Sensibilidade do VPL: preço do lote x taxa de desconto
    st.subheader("Sensibilidade do VPL: preço do lote × taxa de desconto")
    variacoes_preco = [-20, -10, 0, 10, 20]
    taxas = [8, 10, 12, 15, 18]
    matriz = []
    for variacao in variacoes_preco:
        preco = valor_lote * (1 + variacao / 100)
        receb_v = calcular_recebimentos(lotes_longo, pct_a_vista, pct_35x, preco, desconto)
        vgv_v = valor_contratado_por_mes(lotes_longo, pct_a_vista, pct_35x, preco, desconto)
        fluxo_v = construir_fluxo(receb_v, vgv_v, premissas)["Fluxo líquido"].to_numpy()
        matriz.append([vpl(fluxo_v, taxa_mensal(taxa)) / 1e6 for taxa in taxas])
    fig_sens = go.Figure(
        go.Heatmap(
            z=matriz,
            x=[f"{t}% a.a." for t in taxas],
            y=[f"{moeda(valor_lote * (1 + v / 100))[:-3]} ({v:+d}%)" for v in variacoes_preco],
            text=[[f"{valor:,.1f} mi".replace(",", "X").replace(".", ",").replace("X", ".") for valor in linha] for linha in matriz],
            texttemplate="%{text}",
            colorscale="RdYlGn", zmid=0, showscale=False,
        )
    )
    fig_sens.update_layout(margin=dict(l=20, r=20, t=20, b=20), height=360, yaxis_title="Preço médio do lote")
    st.plotly_chart(fig_sens, width="stretch")
    st.caption("Verde: VPL positivo (cria valor). Vermelho: VPL negativo. Valores em R$ milhões.")

    # Resumo anual e exportação
    st.subheader("Resumo anual do fluxo de caixa")
    anual = resumo_anual(fluxo)
    anual_exibicao = anual.copy()
    for coluna in anual_exibicao.columns:
        if coluna != "Ano":
            anual_exibicao[coluna] = anual_exibicao[coluna].apply(moeda_mi)
    st.caption("Valores em R$ milhões; o mês 0 é o mês do lançamento (ano 1 = meses 0 a 11).")
    st.dataframe(anual_exibicao, hide_index=True, width="stretch")
    st.download_button(
        "📥 Exportar Fluxo de Caixa Mensal (CSV)",
        fluxo.to_csv(index=False).encode("utf-8"),
        "fluxo_caixa_demo.csv",
        "text/csv",
    )
