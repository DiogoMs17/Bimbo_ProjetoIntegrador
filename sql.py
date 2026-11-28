"""Validação das consultas SQL executadas pela interface."""

from __future__ import annotations

import re


COMANDOS_BLOQUEADOS = re.compile(
    r"\b(?:INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|COPY|ATTACH|INSTALL|LOAD|EXPORT|IMPORT|"
    r"CALL|PRAGMA|SET|RESET|VACUUM|TRUNCATE|MERGE|GRANT|REVOKE|CHECKPOINT)\b",
    re.IGNORECASE,
)

FUNCOES_EXTERNAS_BLOQUEADAS = re.compile(
    r"\b(?:READ_CSV|READ_CSV_AUTO|READ_PARQUET|READ_JSON|PARQUET_SCAN|CSV_SCAN|"
    r"GLOB|HTTPFS|SQLITE_SCAN|POSTGRES_SCAN|MYSQL_SCAN|DELTA_SCAN)\s*\(",
    re.IGNORECASE,
)


def _remover_comentarios(consulta: str) -> str:
    """Remove comentários SQL simples antes da validação lexical."""

    sem_linha = re.sub(r"--[^\r\n]*", " ", consulta)
    return re.sub(r"/\*.*?\*/", " ", sem_linha, flags=re.DOTALL)


def validar_consulta_leitura(consulta: str) -> tuple[bool, str]:
    """Permite apenas uma consulta SELECT/WITH sobre as views locais."""

    limpa = _remover_comentarios(consulta).strip()
    if not limpa:
        return False, "Digite uma consulta SQL."

    sem_ponto_final = limpa.rstrip(";").strip()
    if ";" in sem_ponto_final:
        return False, "Apenas uma instrução SQL é permitida por execução."

    if not re.match(r"^(?:SELECT|WITH)\b", sem_ponto_final, flags=re.IGNORECASE):
        return False, "A consulta deve começar com SELECT ou WITH."

    comando = COMANDOS_BLOQUEADOS.search(sem_ponto_final)
    if comando:
        return False, f"Comando bloqueado por segurança: {comando.group(0).upper()}."

    funcao = FUNCOES_EXTERNAS_BLOQUEADAS.search(sem_ponto_final)
    if funcao:
        return False, "Funções de leitura de arquivos externos não são permitidas na interface."

    return True, "Consulta de leitura autorizada."
