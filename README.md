# Dashboard de análise financeira — Grupo Bimbo

Aplicação da Sprint 3 que transforma a análise apresentada em um painel interativo. O dashboard usa os CSVs já produzidos pelo pipeline, registra views locais no DuckDB e não altera os dados de origem.

## Execução

Na raiz do projeto:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run .\streamlit_app\app.py
```

No computador usado no desenvolvimento, caso `python` aponte para o atalho da Microsoft Store, use:

```powershell
& 'C:\Users\PC\AppData\Local\Python\bin\python.exe' -m streamlit run .\streamlit_app\app.py
```

## Áreas do aplicativo

- **Dashboard analítico:** visão integrada e análises de crescimento, rentabilidade, liquidez, solvência, caixa, investimento e composição dos passivos.
- **Explorar dados:** filtros sobre a série trimestral normalizada.
- **Consulta SQL:** consultas de leitura sobre as views DuckDB, incluindo os indicadores da Sprint 3.
- **Qualidade:** cobertura, verificações, anomalias e itens de revisão.
- **Sobre o projeto:** método, tecnologias e relação contextual com a ODS 8.

## Controles analíticos

O usuário pode alterar o intervalo histórico, o trimestre focal e a janela usada como referência. A ponte de passivos também aceita dois períodos comparáveis. As ressalvas metodológicas ficam próximas dos gráficos aos quais se aplicam.

## Views adicionais da Sprint 3

| View | Finalidade |
|---|---|
| `indicadores_financeiros` | Série ampla de indicadores e saldos usados no dashboard. |
| `resumo_periodos` | Síntese de períodos selecionados. |
| `resumo_ttm_sprint3` | Indicadores TTM destacados na apresentação. |
| `ponte_liquidez` | Pontes pré-calculadas de liquidez e passivos. |
| `reconciliacao_liquidez` | Conferência dos componentes usados nas pontes. |
| `normalizacao_4t2022` | Evidência da normalização do resultado extraordinário. |
| `eventos_relevantes` | Eventos investigados no histórico. |

## Limitações preservadas no painel

- 4T2013 permanece fora da série trimestral porque o documento disponível é anual;
- os valores de FCO de 1T2008 a 2T2009 têm baixa confiança;
- a dívida financeira explícita não cobre todo o histórico;
- passivos totais não são tratados como sinônimo de dívida;
- valores nominais em MXN não isolam inflação e câmbio;
- o dashboard é acadêmico e não constitui recomendação de investimento ou avaliação de crédito.
