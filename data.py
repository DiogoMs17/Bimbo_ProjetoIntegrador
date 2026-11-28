"""Acesso somente leitura aos datasets processados via DuckDB."""

from __future__ import annotations

from pathlib import Path

import duckdb


RAIZ_PROJETO = Path(__file__).resolve().parents[1]
PASTA_PROCESSADA = RAIZ_PROJETO / "data" / "processed"
PASTA_INTERIM = RAIZ_PROJETO / "data" / "interim"
PASTA_ANALISE = RAIZ_PROJETO / "data" / "analysis"


DATASETS = {
    "dados_trimestrais": PASTA_PROCESSADA / "dados_trimestrais_bmv.csv",
    "dados_reportados": PASTA_PROCESSADA / "dados_reportados_bmv.csv",
    "dados_extraidos": PASTA_INTERIM / "dados_extraidos_bmv.csv",
    "dados_derivados": PASTA_PROCESSADA / "dados_derivados_bmv.csv",
    "matriz_cobertura": PASTA_PROCESSADA / "matriz_cobertura_bmv.csv",
    "anomalias": PASTA_PROCESSADA / "anomalias_bmv.csv",
    "verificacoes_qualidade": PASTA_PROCESSADA / "verificacoes_qualidade_bmv.csv",
    "revisao_extracao": PASTA_PROCESSADA / "revisao_extracao_bmv.csv",
    "indicadores_financeiros": PASTA_ANALISE / "indicadores_financeiros_bmv.csv",
    "resumo_periodos": PASTA_ANALISE / "resumo_periodos_bmv.csv",
    "resumo_ttm_sprint3": PASTA_ANALISE / "resumo_ttm_sprint3_bmv.csv",
    "ponte_liquidez": PASTA_ANALISE / "ponte_liquidez_bmv.csv",
    "reconciliacao_liquidez": PASTA_ANALISE / "reconciliacao_liquidez_bmv.csv",
    "normalizacao_4t2022": PASTA_ANALISE / "normalizacao_4t2022_bmv.csv",
    "eventos_relevantes": PASTA_ANALISE / "eventos_relevantes_bmv.csv",
}


def verificar_datasets() -> list[str]:
    """Retorna os arquivos ausentes, sem alterar qualquer dataset."""

    return [nome for nome, caminho in DATASETS.items() if not caminho.exists()]


def _caminho_sql(caminho: Path) -> str:
    """Prepara um caminho local para uso literal em SQL DuckDB."""

    return caminho.as_posix().replace("'", "''")


def criar_conexao() -> duckdb.DuckDBPyConnection:
    """Cria uma conexão DuckDB em memória e registra views sobre os CSVs."""

    ausentes = verificar_datasets()
    if ausentes:
        nomes = ", ".join(ausentes)
        raise FileNotFoundError(f"Datasets ausentes: {nomes}")

    conexao = duckdb.connect(database=":memory:")
    for nome, caminho in DATASETS.items():
        conexao.execute(
            f"CREATE VIEW {nome} AS SELECT * FROM read_csv_auto('{_caminho_sql(caminho)}', header=true, union_by_name=true)"
        )
    return conexao


def consultar(conexao: duckdb.DuckDBPyConnection, consulta: str, parametros: list | None = None):
    """Executa uma consulta já validada e retorna um DataFrame pandas."""

    return conexao.execute(consulta, parametros or []).df()


def obter_kpis(conexao: duckdb.DuckDBPyConnection) -> dict[str, int | str]:
    """Calcula indicadores da base diretamente das views registradas."""

    resultado = conexao.execute(
        """
        SELECT
            MIN(periodo) AS primeiro_periodo,
            MAX(periodo) AS ultimo_periodo,
            COUNT(DISTINCT periodo) AS periodos,
            COUNT(DISTINCT conceito) AS conceitos,
            COUNT(*) AS registros,
            COUNT(DISTINCT arquivo_fonte) AS documentos
        FROM dados_trimestrais
        """
    ).fetchone()
    return {
        "primeiro_periodo": resultado[0] or "n/d",
        "ultimo_periodo": resultado[1] or "n/d",
        "periodos": int(resultado[2] or 0),
        "conceitos": int(resultado[3] or 0),
        "registros": int(resultado[4] or 0),
        "documentos": int(resultado[5] or 0),
    }
