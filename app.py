"""Dashboard de análise financeira do Grupo Bimbo — Sprint 3."""

from __future__ import annotations

import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st


RAIZ_PROJETO = Path(__file__).resolve().parents[1]
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

from streamlit_app.analise import (  # noqa: E402
    COLUNAS_COMPONENTES_PASSIVOS,
    calcular_ponte_passivos,
    formatar_numero,
    medianas_referencia,
    montar_diagnostico,
    obter_linha_periodo,
    preparar_indicadores,
    resumir_blocos_historicos,
)
from streamlit_app.data import DATASETS, criar_conexao, obter_kpis, consultar  # noqa: E402
from streamlit_app.sql import validar_consulta_leitura  # noqa: E402


st.set_page_config(page_title="Análise financeira — Grupo Bimbo", page_icon="📊", layout="wide")


CONSULTAS_EXEMPLO = {
    "Conceitos disponíveis": """SELECT conceito, COUNT(*) AS registros
FROM dados_trimestrais GROUP BY conceito ORDER BY registros DESC, conceito;""",
    "Histórico da receita": """SELECT periodo, valor_milhares_mxn, e_derivado, confianca
FROM dados_trimestrais WHERE conceito = 'revenue' ORDER BY periodo;""",
    "Indicadores da Sprint 3": """SELECT periodo, receita_ttm, margem_operacional_ttm_pct,
       roa_ttm_pct, roe_ttm_pct, liquidez_corrente,
       passivos_sobre_ativos_pct, cobertura_juros_ttm,
       margem_fluxo_caixa_livre_ttm_pct, cobertura_ocf_capex_ttm
FROM indicadores_financeiros ORDER BY ano, trimestre;""",
    "Cobertura por conceito": """SELECT conceito, situacao, COUNT(*) AS periodos
FROM matriz_cobertura GROUP BY conceito, situacao ORDER BY conceito, situacao;""",
    "Conferências de qualidade": """SELECT escopo, situacao, COUNT(*) AS quantidade
FROM verificacoes_qualidade GROUP BY escopo, situacao ORDER BY escopo, situacao;""",
}


ROTULOS_GRAFICOS = {
    "receita_ttm_milhoes": "Receita TTM (MXN mi)",
    "crescimento_receita_aa_pct": "Crescimento a/a (%)",
    "margem_operacional_ttm_pct": "Margem operacional TTM (%)",
    "margem_liquida_ttm_pct": "Margem líquida TTM (%)",
    "roa_ttm_pct": "ROA TTM (%)",
    "roe_ttm_pct": "ROE TTM (%)",
    "liquidez_corrente": "Liquidez corrente",
    "liquidez_seca": "Liquidez seca",
    "capital_giro_milhoes": "Capital de giro (MXN mi)",
    "ciclo_conversao_caixa_dias": "Ciclo de conversão de caixa (dias)",
    "caixa_sobre_ativos_circulantes_pct": "Caixa (%)",
    "contas_receber_sobre_ativos_circulantes_pct": "Contas a receber (%)",
    "estoques_sobre_ativos_circulantes_pct": "Estoques (%)",
    "passivos_sobre_ativos_pct": "Passivos/ativos (%)",
    "passivos_sobre_patrimonio": "Passivos/patrimônio (x)",
    "cobertura_juros_ttm": "Cobertura de juros (x)",
    "margem_ocf_ttm_pct": "Margem FCO TTM (%)",
    "margem_fluxo_caixa_livre_ttm_pct": "Margem FCL TTM (%)",
    "fluxo_caixa_livre_ttm_milhoes": "FCL TTM (MXN mi)",
    "cobertura_ocf_capex_ttm": "FCO/CapEx TTM (x)",
}


@st.cache_resource(show_spinner=False)
def carregar_conexao():
    """Mantém uma conexão DuckDB somente leitura durante a sessão."""

    return criar_conexao()


@st.cache_data(show_spinner=False)
def carregar_indicadores(_conexao) -> pd.DataFrame:
    dados = consultar(_conexao, "SELECT * FROM indicadores_financeiros ORDER BY ano, trimestre")
    return preparar_indicadores(dados)


def valor(linha: pd.Series, coluna: str) -> float:
    return pd.to_numeric(pd.Series([linha.get(coluna)]), errors="coerce").iloc[0]


def exibir_metricas(linha: pd.Series) -> None:
    crescimento = valor(linha, "crescimento_receita_aa_pct")
    with st.container(horizontal=True):
        st.metric(
            "Receita TTM",
            f"MXN {formatar_numero(valor(linha, 'receita_ttm_milhoes'))} mi",
            delta=f"{formatar_numero(crescimento)}% a/a",
            border=True,
        )
        st.metric("Margem operacional", f"{formatar_numero(valor(linha, 'margem_operacional_ttm_pct'))}%", border=True)
        st.metric("ROA TTM", f"{formatar_numero(valor(linha, 'roa_ttm_pct'))}%", border=True)
        st.metric("ROE TTM", f"{formatar_numero(valor(linha, 'roe_ttm_pct'))}%", border=True)
        st.metric("Liquidez corrente", f"{formatar_numero(valor(linha, 'liquidez_corrente'), 3)}x", border=True)
        st.metric("Margem FCL", f"{formatar_numero(valor(linha, 'margem_fluxo_caixa_livre_ttm_pct'))}%", border=True)


def grafico_linhas(dados: pd.DataFrame, colunas: list[str], titulo: str, legenda: str | None = None) -> None:
    presentes = [coluna for coluna in colunas if coluna in dados]
    if not presentes or dados.empty:
        st.info("Não há observações suficientes para este gráfico no intervalo escolhido.")
        return
    quadro = dados[["periodo_pt", *presentes]].rename(
        columns={"periodo_pt": "Período", **{coluna: ROTULOS_GRAFICOS[coluna] for coluna in presentes}}
    )
    nomes = [ROTULOS_GRAFICOS[coluna] for coluna in presentes]
    with st.container(border=True):
        st.subheader(titulo)
        if legenda:
            st.caption(legenda)
        st.line_chart(quadro, x="Período", y=nomes, height=330)


def tabela_formatada(dados: pd.DataFrame, casas: int = 1) -> pd.DataFrame:
    quadro = dados.copy()
    for coluna in quadro.select_dtypes(include="number").columns:
        quadro[coluna] = quadro[coluna].map(lambda numero: formatar_numero(numero, casas))
    return quadro


def painel_visao_geral(dados: pd.DataFrame, linha: pd.Series, referencia: pd.DataFrame) -> None:
    st.subheader("Diagnóstico integrado")
    st.write(
        "A leitura combina desempenho, estrutura financeira e caixa. A classificação compara o período "
        "selecionado à mediana da janela de referência, sem criar uma nota de crédito."
    )
    diagnostico = montar_diagnostico(linha, medianas_referencia(referencia))
    st.dataframe(diagnostico, width="stretch", hide_index=True)
    esquerda, direita = st.columns(2)
    with esquerda:
        grafico_linhas(dados, ["receita_ttm_milhoes"], "Escala da operação", "Receita em quatro trimestres, em milhões de MXN.")
    with direita:
        grafico_linhas(
            dados,
            ["margem_operacional_ttm_pct", "margem_fluxo_caixa_livre_ttm_pct"],
            "Operação e conversão em caixa",
            "Percentuais TTM reduzem a sazonalidade trimestral.",
        )
    st.info(
        "Leitura central da Sprint 3: a escala e a geração de caixa não eliminam a pressão observada "
        "na rentabilidade recente, na liquidez de curto prazo e na cobertura de juros."
    )


def painel_crescimento(dados: pd.DataFrame, todos_dados: pd.DataFrame, conexao) -> None:
    st.subheader("Crescimento e rentabilidade")
    st.dataframe(tabela_formatada(resumir_blocos_historicos(todos_dados)), width="stretch", hide_index=True)
    esquerda, direita = st.columns(2)
    with esquerda:
        grafico_linhas(
            dados,
            ["receita_ttm_milhoes"],
            "Receita TTM",
        )
        grafico_linhas(dados, ["crescimento_receita_aa_pct"], "Crescimento da receita")
    with direita:
        grafico_linhas(
            dados,
            ["margem_operacional_ttm_pct", "roa_ttm_pct", "roe_ttm_pct"],
            "Margem e retorno",
            "ROA e ROE usam médias móveis dos saldos quando a janela está disponível.",
        )
    if "2022-Q4" in dados["periodo"].values:
        st.warning(
            "4T2022 contém efeito extraordinário relevante. A apresentação normaliza o lucro para evitar "
            "interpretar esse pico como melhora recorrente da operação."
        )
        with st.expander("Ver normalização de 4T2022"):
            normalizacao = consultar(conexao, "SELECT * FROM normalizacao_4t2022")
            normalizacao = normalizacao.rename(
                columns={
                    "periodo": "Período",
                    "receita_milhares_mxn": "Receita (MXN mil)",
                    "lucro_liquido_reportado_milhares_mxn": "Lucro reportado (MXN mil)",
                    "operacoes_descontinuadas_milhares_mxn": "Operações descontinuadas (MXN mil)",
                    "lucro_sem_operacoes_descontinuadas_milhares_mxn": "Lucro sem operações descontinuadas (MXN mil)",
                    "margem_liquida_reportada_pct": "Margem reportada (%)",
                    "margem_sem_operacoes_descontinuadas_pct": "Margem normalizada (%)",
                    "fonte": "Fonte",
                }
            )
            st.dataframe(tabela_formatada(normalizacao), width="stretch", hide_index=True)


def painel_liquidez(dados: pd.DataFrame, linha: pd.Series) -> None:
    st.subheader("Liquidez e capital de giro")
    with st.container(horizontal=True):
        st.metric("Liquidez corrente", f"{formatar_numero(valor(linha, 'liquidez_corrente'), 3)}x", border=True)
        st.metric("Liquidez seca", f"{formatar_numero(valor(linha, 'liquidez_seca'), 3)}x", border=True)
        st.metric("Capital de giro", f"MXN {formatar_numero(valor(linha, 'capital_giro_milhoes'))} mi", border=True)
        st.metric("Ciclo de caixa", f"{formatar_numero(valor(linha, 'ciclo_conversao_caixa_dias'))} dias", border=True)
    esquerda, direita = st.columns(2)
    with esquerda:
        grafico_linhas(dados, ["liquidez_corrente", "liquidez_seca"], "Cobertura de curto prazo")
        grafico_linhas(dados, ["capital_giro_milhoes"], "Capital de giro")
    with direita:
        grafico_linhas(
            dados,
            ["caixa_sobre_ativos_circulantes_pct", "contas_receber_sobre_ativos_circulantes_pct", "estoques_sobre_ativos_circulantes_pct"],
            "Composição dos ativos circulantes",
        )
        grafico_linhas(dados, ["ciclo_conversao_caixa_dias"], "Ciclo de conversão de caixa")
    st.caption(
        "O ciclo financeiro tem cobertura a partir de 1T2017. A conta usada no prazo de pagamento "
        "inclui outras obrigações além de fornecedores; o indicador é uma aproximação operacional."
    )


def painel_solvencia(dados: pd.DataFrame, linha: pd.Series) -> None:
    st.subheader("Solvência e cobertura financeira")
    with st.container(horizontal=True):
        st.metric("Passivos/ativos", f"{formatar_numero(valor(linha, 'passivos_sobre_ativos_pct'))}%", border=True)
        st.metric("Passivos/patrimônio", f"{formatar_numero(valor(linha, 'passivos_sobre_patrimonio'), 2)}x", border=True)
        st.metric("Cobertura de juros", f"{formatar_numero(valor(linha, 'cobertura_juros_ttm'), 2)}x", border=True)
    esquerda, direita = st.columns(2)
    with esquerda:
        grafico_linhas(dados, ["passivos_sobre_ativos_pct"], "Participação dos passivos nos ativos")
    with direita:
        grafico_linhas(
            dados,
            ["passivos_sobre_patrimonio", "cobertura_juros_ttm"],
            "Alavancagem patrimonial e cobertura de juros",
        )
    st.warning(
        "A série de dívida financeira explicitamente publicada não cobre todo o histórico. O painel usa "
        "passivos totais como medida estrutural, mas não os trata como sinônimo de dívida bancária ou de mercado."
    )


def painel_caixa(dados: pd.DataFrame, linha: pd.Series) -> None:
    st.subheader("Caixa e investimentos")
    with st.container(horizontal=True):
        st.metric("Margem FCO", f"{formatar_numero(valor(linha, 'margem_ocf_ttm_pct'))}%", border=True)
        st.metric("Margem FCL", f"{formatar_numero(valor(linha, 'margem_fluxo_caixa_livre_ttm_pct'))}%", border=True)
        st.metric("Fluxo de caixa livre", f"MXN {formatar_numero(valor(linha, 'fluxo_caixa_livre_ttm_milhoes'))} mi", border=True)
        st.metric("FCO/CapEx", f"{formatar_numero(valor(linha, 'cobertura_ocf_capex_ttm'), 2)}x", border=True)
    esquerda, direita = st.columns(2)
    with esquerda:
        grafico_linhas(dados, ["margem_ocf_ttm_pct", "margem_fluxo_caixa_livre_ttm_pct"], "Margens de caixa")
        grafico_linhas(dados, ["fluxo_caixa_livre_ttm_milhoes"], "Fluxo de caixa livre TTM")
    with direita:
        grafico_linhas(dados, ["cobertura_ocf_capex_ttm"], "Cobertura dos investimentos")
        grafico_linhas(dados, ["cobertura_juros_ttm"], "Cobertura de juros")
    if dados["e_ocf_baixa_confianca"].fillna(False).astype(bool).any():
        st.warning(
            "O intervalo inclui valores de FCO entre 1T2008 e 2T2009 classificados como baixa confiança. "
            "Use esse trecho apenas como sinal exploratório."
        )


def painel_passivos(dados: pd.DataFrame) -> None:
    st.subheader("Composição dos passivos")
    colunas = [coluna for coluna in COLUNAS_COMPONENTES_PASSIVOS if coluna in dados]
    disponiveis = dados.loc[dados[colunas].notna().any(axis=1)].copy()
    if len(disponiveis) < 2:
        st.info("Não há dois períodos com componentes suficientes para montar a ponte.")
        return
    periodos = disponiveis["periodo"].tolist()
    rotulos = dict(zip(disponiveis["periodo"], disponiveis["periodo_pt"]))
    with st.container(horizontal=True):
        inicial = st.selectbox(
            "Período inicial",
            periodos[:-1],
            index=max(0, len(periodos) - 5),
            format_func=lambda item: rotulos[item],
        )
        finais = [periodo for periodo in periodos if periodo > inicial]
        final = st.selectbox("Período final", finais, index=len(finais) - 1, format_func=lambda item: rotulos[item])
    ponte = calcular_ponte_passivos(disponiveis, inicial, final)
    if ponte.empty:
        st.info("Os períodos escolhidos não têm componentes comparáveis.")
        return
    cores = alt.condition(alt.datum["Variação (MXN mi)"] >= 0, alt.value("#D7193F"), alt.value("#243685"))
    grafico = (
        alt.Chart(ponte)
        .mark_bar()
        .encode(
            x=alt.X("Variação (MXN mi):Q", title="Variação (MXN milhões)"),
            y=alt.Y("Componente:N", sort="-x", title=None),
            color=cores,
            tooltip=[
                alt.Tooltip("Componente:N"),
                alt.Tooltip("Saldo inicial (MXN mi):Q", format=",.1f"),
                alt.Tooltip("Saldo final (MXN mi):Q", format=",.1f"),
                alt.Tooltip("Variação (MXN mi):Q", format=",.1f"),
            ],
        )
        .properties(height=max(320, len(ponte) * 34))
    )
    st.altair_chart(grafico, width="stretch")
    st.dataframe(tabela_formatada(ponte), width="stretch", hide_index=True)
    linha_inicial = obter_linha_periodo(disponiveis, inicial)
    linha_final = obter_linha_periodo(disponiveis, final)
    st.info(
        f"No intervalo, a liquidez corrente passou de {formatar_numero(valor(linha_inicial, 'liquidez_corrente'), 3)}x "
        f"para {formatar_numero(valor(linha_final, 'liquidez_corrente'), 3)}x. "
        "A ponte explica mudanças nas contas divulgadas, mas não comprova desalavancagem."
    )


def pagina_dashboard(conexao) -> None:
    st.title("Análise financeira — Grupo Bimbo")
    st.caption("Projeto Integrador III · Sprint 3 · valores nominais em MXN")
    todos_dados = carregar_indicadores(conexao)
    anos = todos_dados["ano"].dropna().astype(int)
    ano_minimo, ano_maximo = int(anos.min()), int(anos.max())
    with st.sidebar:
        st.header("Recorte analítico")
        intervalo = st.slider("Intervalo", ano_minimo, ano_maximo, (ano_minimo, ano_maximo))
        dados = todos_dados.loc[todos_dados["ano"].between(*intervalo)].copy()
        periodos = dados["periodo"].tolist()
        periodo_referencia = st.selectbox(
            "Período de leitura",
            list(reversed(periodos)),
            format_func=lambda item: dados.loc[dados["periodo"] == item, "periodo_pt"].iloc[0],
        )
        tipo_referencia = st.selectbox("Janela de comparação", ["2021–2026 (apresentação)", "Intervalo selecionado"])
    linha = obter_linha_periodo(dados, periodo_referencia)
    referencia = (
        todos_dados.loc[todos_dados["ano"].between(2021, 2026)]
        if tipo_referencia.startswith("2021")
        else dados
    )
    st.subheader(f"Retrato de {linha['periodo_pt']}")
    exibir_metricas(linha)
    dimensao = st.segmented_control(
        "Dimensão da análise",
        ["Visão geral", "Crescimento e rentabilidade", "Liquidez", "Solvência", "Caixa e investimentos", "Composição dos passivos"],
        default="Visão geral",
        selection_mode="single",
        width="stretch",
    )
    if dimensao == "Crescimento e rentabilidade":
        painel_crescimento(dados, todos_dados, conexao)
    elif dimensao == "Liquidez":
        painel_liquidez(dados, linha)
    elif dimensao == "Solvência":
        painel_solvencia(dados, linha)
    elif dimensao == "Caixa e investimentos":
        painel_caixa(dados, linha)
    elif dimensao == "Composição dos passivos":
        painel_passivos(dados)
    else:
        painel_visao_geral(dados, linha, referencia)
    with st.expander("Metodologia e limites de interpretação"):
        st.markdown(
            """
            - A série possui 73 trimestres, de 1T2008 a 2T2026; o relatório anual de 4T2013 não foi tratado como trimestre.
            - Indicadores TTM somam quatro trimestres e reduzem sazonalidade, mas não removem inflação ou câmbio.
            - FCL é calculado como fluxo de caixa operacional menos CapEx.
            - Os dados de FCO entre 1T2008 e 2T2009 têm baixa confiança.
            - A dívida financeira explícita tem cobertura parcial; passivos totais não são sinônimo de dívida.
            - O painel apoia análise acadêmica e não constitui recomendação de investimento ou avaliação de crédito.
            """
        )


def mostrar_kpis_base(conexao) -> None:
    kpis = obter_kpis(conexao)
    with st.container(horizontal=True):
        st.metric("Período inicial", kpis["primeiro_periodo"], border=True)
        st.metric("Período final", kpis["ultimo_periodo"], border=True)
        st.metric("Trimestres", f"{kpis['periodos']:,}".replace(",", "."), border=True)
        st.metric("Conceitos", f"{kpis['conceitos']:,}".replace(",", "."), border=True)
        st.metric("Registros", f"{kpis['registros']:,}".replace(",", "."), border=True)


def pagina_explorar(conexao) -> None:
    st.title("Explorar a base trimestral")
    mostrar_kpis_base(conexao)
    opcoes = consultar(
        conexao,
        """SELECT DISTINCT ano, trimestre, demonstracao, conceito, tipo_periodo, e_derivado
        FROM dados_trimestrais ORDER BY ano, trimestre""",
    )
    anos = sorted(opcoes["ano"].dropna().astype(int).unique().tolist())
    demonstracoes = sorted(opcoes["demonstracao"].dropna().astype(str).unique().tolist())
    conceitos = sorted(opcoes["conceito"].dropna().astype(str).unique().tolist())
    tipos_periodo = sorted(opcoes["tipo_periodo"].dropna().astype(str).unique().tolist())
    with st.sidebar:
        st.header("Filtros da exploração")
        anos_selecionados = st.multiselect("Ano", anos)
        trimestres = st.multiselect("Trimestre", [1, 2, 3, 4])
        demonstracoes_selecionadas = st.multiselect("Demonstração", demonstracoes)
        conceitos_selecionados = st.multiselect("Conceito", conceitos)
        tipos_selecionados = st.multiselect("Tipo de período", tipos_periodo)
        origem = st.selectbox("Origem", ["Todos", "Reportado", "Derivado"])
        confianca_minima = st.slider("Confiança mínima", 0.0, 1.0, 0.0, 0.05)
    condicoes = ["1 = 1"]
    parametros: list = []
    filtros = [
        (anos_selecionados, "ano"),
        (trimestres, "trimestre"),
        (demonstracoes_selecionadas, "demonstracao"),
        (conceitos_selecionados, "conceito"),
        (tipos_selecionados, "tipo_periodo"),
    ]
    for selecionados, coluna in filtros:
        if selecionados:
            condicoes.append(f"{coluna} IN (SELECT * FROM UNNEST(?))")
            parametros.append(selecionados)
    if origem == "Reportado":
        condicoes.append("e_derivado = false")
    elif origem == "Derivado":
        condicoes.append("e_derivado = true")
    if confianca_minima > 0:
        condicoes.append("confianca >= ?")
        parametros.append(confianca_minima)
    consulta = f"""SELECT ano, trimestre, periodo, demonstracao, conceito,
        valor_milhares_mxn, unidade, tipo_periodo, e_derivado, confianca,
        metodo, arquivo_fonte, pagina_fonte FROM dados_trimestrais
        WHERE {' AND '.join(condicoes)} ORDER BY ano, trimestre, demonstracao, conceito LIMIT 5000"""
    try:
        dados = consultar(conexao, consulta, parametros)
        st.caption(f"{len(dados):,} registros exibidos (limite visual: 5.000).".replace(",", "."))
        st.dataframe(dados, width="stretch", hide_index=True)
    except Exception as erro:
        st.error(f"Não foi possível aplicar os filtros: {erro}")


def renderizar_editor_sql(conteudo: str) -> str:
    try:
        from streamlit_ace import st_ace

        return st_ace(value=conteudo, language="sql", theme="chrome", height=220, font_size=14, key="editor_sql_ace") or conteudo
    except ImportError:
        return st.text_area("SQL", value=conteudo, height=220, key="editor_sql_textarea")


def pagina_sql(conexao) -> None:
    st.title("Consulta SQL")
    st.write("As consultas são executadas em modo somente leitura sobre views locais do DuckDB.")
    exemplo = st.selectbox("Consulta de exemplo", list(CONSULTAS_EXEMPLO))
    if st.button("Restaurar exemplo"):
        st.session_state["consulta_sql"] = CONSULTAS_EXEMPLO[exemplo]
    consulta = renderizar_editor_sql(st.session_state.get("consulta_sql", CONSULTAS_EXEMPLO[exemplo]))
    st.session_state["consulta_sql"] = consulta
    with st.expander("Tabelas disponíveis"):
        st.dataframe(
            pd.DataFrame([{"tabela": nome, "arquivo": str(caminho.relative_to(RAIZ_PROJETO))} for nome, caminho in DATASETS.items()]),
            width="stretch",
            hide_index=True,
        )
    if st.button("Executar", type="primary"):
        autorizada, mensagem = validar_consulta_leitura(consulta)
        if not autorizada:
            st.error(mensagem)
            return
        try:
            resultado = consultar(conexao, consulta)
            st.success(mensagem)
            st.dataframe(resultado.head(5000), width="stretch", hide_index=True)
            st.download_button(
                "Baixar resultado CSV",
                data=resultado.to_csv(index=False).encode("utf-8-sig"),
                file_name="resultado_consulta_bimbo.csv",
                mime="text/csv",
            )
        except Exception as erro:
            st.error(f"Erro ao executar SQL: {erro}")


def pagina_qualidade(conexao) -> None:
    st.title("Qualidade e rastreabilidade")
    cobertura = consultar(
        conexao,
        "SELECT conceito, situacao, COUNT(*) AS periodos FROM matriz_cobertura GROUP BY conceito, situacao ORDER BY conceito, situacao",
    )
    verificacoes = consultar(
        conexao,
        "SELECT escopo, situacao, COUNT(*) AS quantidade FROM verificacoes_qualidade GROUP BY escopo, situacao ORDER BY escopo, situacao",
    )
    anomalias = consultar(conexao, "SELECT * FROM anomalias ORDER BY periodo_atual, conceito")
    revisoes = consultar(conexao, "SELECT * FROM revisao_extracao ORDER BY ano, trimestre, conceito")
    esquerda, direita = st.columns(2)
    with esquerda:
        st.subheader("Cobertura por conceito")
        st.dataframe(cobertura, width="stretch", hide_index=True)
    with direita:
        st.subheader("Status das verificações")
        st.dataframe(verificacoes, width="stretch", hide_index=True)
        st.bar_chart(verificacoes, x="situacao", y="quantidade", color="escopo")
    st.subheader("Anomalias sinalizadas")
    st.caption("Sinalizadores orientam revisão; não corrigem valores automaticamente.")
    st.dataframe(anomalias, width="stretch", hide_index=True)
    st.subheader("Itens de revisão da extração")
    st.dataframe(revisoes, width="stretch", hide_index=True)


def pagina_sobre() -> None:
    st.title("Sobre o projeto")
    st.markdown(
        """
        O dashboard operacionaliza a análise de balanço apresentada na Sprint 3 do Projeto Integrador III.
        A extração parte de demonstrativos públicos do Grupo Bimbo divulgados pela BMV; os dados são
        normalizados em CSV, consultados localmente com DuckDB e apresentados com Streamlit.

        A relação com a ODS 8 — Trabalho Decente e Crescimento Econômico — é contextual: a leitura de
        crescimento, investimento e sustentabilidade financeira ajuda a discutir a capacidade de uma empresa
        manter operações e investimentos no tempo. Ela não altera os critérios financeiros da análise.
        """
    )
    with st.expander("Arquivos registrados no painel"):
        st.dataframe(
            pd.DataFrame([{"view": nome, "arquivo": str(caminho.relative_to(RAIZ_PROJETO))} for nome, caminho in DATASETS.items()]),
            width="stretch",
            hide_index=True,
        )


def main() -> None:
    try:
        conexao = carregar_conexao()
    except Exception as erro:
        st.error(f"Não foi possível carregar a base: {erro}")
        st.stop()
    with st.sidebar:
        st.title("Grupo Bimbo")
        st.caption("Análise de balanço financeiro")
        pagina = st.selectbox("Área", ["Dashboard analítico", "Explorar dados", "Consulta SQL", "Qualidade", "Sobre o projeto"])
    if pagina == "Explorar dados":
        pagina_explorar(conexao)
    elif pagina == "Consulta SQL":
        pagina_sql(conexao)
    elif pagina == "Qualidade":
        pagina_qualidade(conexao)
    elif pagina == "Sobre o projeto":
        pagina_sobre()
    else:
        pagina_dashboard(conexao)


if __name__ == "__main__":
    main()
