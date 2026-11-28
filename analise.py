"""Regras de preparação e leitura dos indicadores financeiros da Sprint 3."""

from __future__ import annotations

import math

import pandas as pd


COLUNAS_COMPONENTES_PASSIVOS = {
    "contas_a_pagar_circulantes": "Contas a pagar",
    "passivos_fiscais_circulantes": "Passivos fiscais circulantes",
    "passivos_arrendamento_circulantes": "Arrendamentos circulantes",
    "outros_passivos_financeiros_circulantes": "Outros passivos financeiros circulantes",
    "outros_passivos_nao_financeiros_circulantes": "Outros passivos não financeiros circulantes",
    "outras_provisoes_circulantes": "Outras provisões circulantes",
    "divida_financeira_longo_prazo": "Dívida financeira de longo prazo",
    "passivos_arrendamento_nao_circulantes": "Arrendamentos não circulantes",
    "outros_passivos_financeiros_nao_circulantes": "Outros passivos financeiros não circulantes",
    "outras_provisoes_nao_circulantes": "Outras provisões não circulantes",
}


def formatar_periodo(periodo: str) -> str:
    """Converte 2026-Q2 para a notação usada na apresentação: 2T2026."""

    texto = str(periodo)
    if "-Q" not in texto:
        return texto
    ano, trimestre = texto.split("-Q", maxsplit=1)
    return f"{trimestre}T{ano}"


def formatar_numero(valor: float, casas: int = 1) -> str:
    """Formata número no padrão brasileiro sem depender da localidade do sistema."""

    if valor is None or pd.isna(valor):
        return "n/d"
    texto = f"{float(valor):,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def preparar_indicadores(dados: pd.DataFrame) -> pd.DataFrame:
    """Ordena a série e cria campos de apresentação, preservando a base original."""

    quadro = dados.copy()
    quadro["ano"] = pd.to_numeric(quadro["ano"], errors="coerce").astype("Int64")
    quadro["trimestre"] = pd.to_numeric(quadro["trimestre"], errors="coerce").astype("Int64")
    quadro = quadro.sort_values(["ano", "trimestre"]).reset_index(drop=True)
    quadro["periodo_pt"] = quadro["periodo"].map(formatar_periodo)
    quadro["ordem_periodo"] = quadro["ano"].astype(float) * 4 + quadro["trimestre"].astype(float)

    for coluna in [
        "receita_ttm",
        "capital_giro",
        "fluxo_caixa_livre_ttm",
        "fluxo_caixa_operacional_ttm",
        "capex_ttm",
    ]:
        if coluna in quadro:
            quadro[f"{coluna}_milhoes"] = pd.to_numeric(quadro[coluna], errors="coerce") / 1_000
    return quadro


def obter_linha_periodo(dados: pd.DataFrame, periodo: str) -> pd.Series:
    """Retorna uma observação trimestral e falha de forma explícita se ela não existir."""

    recorte = dados.loc[dados["periodo"] == periodo]
    if recorte.empty:
        raise ValueError(f"Período não encontrado: {periodo}")
    return recorte.iloc[-1]


def medianas_referencia(dados: pd.DataFrame) -> pd.Series:
    """Calcula medianas para as dimensões comparadas no diagnóstico."""

    colunas = [
        "crescimento_receita_aa_pct",
        "margem_operacional_ttm_pct",
        "roa_ttm_pct",
        "roe_ttm_pct",
        "liquidez_corrente",
        "passivos_sobre_ativos_pct",
        "cobertura_juros_ttm",
        "margem_fluxo_caixa_livre_ttm_pct",
        "cobertura_ocf_capex_ttm",
    ]
    presentes = [coluna for coluna in colunas if coluna in dados]
    return dados[presentes].apply(pd.to_numeric, errors="coerce").median(numeric_only=True)


def _comparar(valor: float, referencia: float, maior_melhor: bool = True) -> str:
    if pd.isna(valor) or pd.isna(referencia):
        return "Sem base suficiente"
    favoravel = valor >= referencia if maior_melhor else valor <= referencia
    return "Acima da referência" if favoravel else "Abaixo da referência"


def montar_diagnostico(linha: pd.Series, medianas: pd.Series) -> pd.DataFrame:
    """Produz a leitura integrada da apresentação para o período selecionado."""

    crescimento = linha.get("crescimento_receita_aa_pct", math.nan)
    margem = linha.get("margem_operacional_ttm_pct", math.nan)
    roa = linha.get("roa_ttm_pct", math.nan)
    roe = linha.get("roe_ttm_pct", math.nan)
    liquidez = linha.get("liquidez_corrente", math.nan)
    capital_giro = linha.get("capital_giro_milhoes", math.nan)
    passivos_ativos = linha.get("passivos_sobre_ativos_pct", math.nan)
    cobertura_juros = linha.get("cobertura_juros_ttm", math.nan)
    margem_fcl = linha.get("margem_fluxo_caixa_livre_ttm_pct", math.nan)
    cobertura_capex = linha.get("cobertura_ocf_capex_ttm", math.nan)

    rentabilidade = "Retorno abaixo da referência"
    if all(
        valor >= medianas.get(nome, math.inf)
        for valor, nome in [
            (margem, "margem_operacional_ttm_pct"),
            (roa, "roa_ttm_pct"),
            (roe, "roe_ttm_pct"),
        ]
        if not pd.isna(valor)
    ):
        rentabilidade = "Retorno sustentado"

    return pd.DataFrame(
        [
            {
                "Dimensão": "Crescimento",
                "Leitura": _comparar(crescimento, medianas.get("crescimento_receita_aa_pct", math.nan)),
                "Evidência": f"Receita TTM: {formatar_numero(crescimento)}% a/a",
                "Ressalva": "Variações nominais em MXN; não isolam inflação nem câmbio.",
            },
            {
                "Dimensão": "Rentabilidade",
                "Leitura": rentabilidade,
                "Evidência": (
                    f"Margem op. {formatar_numero(margem)}%; ROA {formatar_numero(roa)}%; "
                    f"ROE {formatar_numero(roe)}%"
                ),
                "Ressalva": "Eventos extraordinários podem distorcer o lucro líquido.",
            },
            {
                "Dimensão": "Liquidez",
                "Leitura": "Pressão de curto prazo" if liquidez < 1 else "Cobertura acima de 1",
                "Evidência": (
                    f"Liquidez corrente {formatar_numero(liquidez, 3)}; "
                    f"capital de giro MXN {formatar_numero(capital_giro)} mi"
                ),
                "Ressalva": "A leitura deve considerar composição dos ativos e ciclo de caixa.",
            },
            {
                "Dimensão": "Solvência",
                "Leitura": "Pressão financeira" if cobertura_juros < 3 else "Cobertura mais confortável",
                "Evidência": (
                    f"Passivos/ativos {formatar_numero(passivos_ativos)}%; "
                    f"cobertura de juros {formatar_numero(cobertura_juros, 2)}x"
                ),
                "Ressalva": "Passivos totais não equivalem à dívida bancária e de mercado.",
            },
            {
                "Dimensão": "Caixa e investimento",
                "Leitura": "Geração cobre o investimento" if cobertura_capex >= 1 and margem_fcl > 0 else "Cobertura limitada",
                "Evidência": (
                    f"Margem FCL {formatar_numero(margem_fcl)}%; "
                    f"FCO/CapEx {formatar_numero(cobertura_capex, 2)}x"
                ),
                "Ressalva": "FCL é uma métrica derivada: FCO menos CapEx.",
            },
        ]
    )


def resumir_blocos_historicos(dados: pd.DataFrame) -> pd.DataFrame:
    """Resume os quatro blocos temporais usados na apresentação final."""

    blocos = [
        (2008, 2011, "2008–2011"),
        (2012, 2015, "2012–2015"),
        (2016, 2020, "2016–2020"),
        (2021, 2026, "2021–2026"),
    ]
    linhas = []
    for inicio, fim, rotulo in blocos:
        recorte = dados.loc[dados["ano"].between(inicio, fim)]
        linhas.append(
            {
                "Bloco": rotulo,
                "Crescimento mediano (%)": recorte["crescimento_receita_aa_pct"].median(),
                "ROA mediano (%)": recorte["roa_ttm_pct"].median(),
                "ROE mediano (%)": recorte["roe_ttm_pct"].median(),
                "Margem operacional mediana (%)": recorte["margem_operacional_ttm_pct"].median(),
                "Trimestres": len(recorte),
            }
        )
    return pd.DataFrame(linhas)


def calcular_ponte_passivos(dados: pd.DataFrame, periodo_inicial: str, periodo_final: str) -> pd.DataFrame:
    """Calcula a variação dos componentes de passivos entre dois trimestres."""

    inicio = obter_linha_periodo(dados, periodo_inicial)
    fim = obter_linha_periodo(dados, periodo_final)
    linhas = []
    for coluna, rotulo in COLUNAS_COMPONENTES_PASSIVOS.items():
        valor_inicial = pd.to_numeric(pd.Series([inicio.get(coluna)]), errors="coerce").iloc[0]
        valor_final = pd.to_numeric(pd.Series([fim.get(coluna)]), errors="coerce").iloc[0]
        if pd.isna(valor_inicial) or pd.isna(valor_final):
            continue
        linhas.append(
            {
                "Componente": rotulo,
                "Variação (MXN mi)": (valor_final - valor_inicial) / 1_000,
                "Saldo inicial (MXN mi)": valor_inicial / 1_000,
                "Saldo final (MXN mi)": valor_final / 1_000,
            }
        )
    return pd.DataFrame(linhas).sort_values("Variação (MXN mi)")
