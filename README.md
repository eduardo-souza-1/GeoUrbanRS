# GeoUrban RS

Como a expansão urbana transformou coberturas não urbanas no Rio Grande do Sul entre 1985 e 2025?

[Abrir o explorador](https://eduardo-souza-1.github.io/GeoUrbanRS/)

Explorador de expansão urbana com filtros por ano, região e município. Inclui séries, rankings, origens das áreas urbanizadas e 20.377 mapas de detalhe para os 497 municípios, de 1985 a 2025. Projeto desenvolvido no contexto do Space Tech Bootcamp do Future Tech Leaders Brasil.

## Resultado principal

Nos **497 municípios**, a área classificada como urbana passa de **146.411,65 ha (1985)** para **288.522,19 ha (2025)**: aumento líquido de **142.110,54 ha (97,06%)**. Os indicadores usam as exportações municipais processadas e auditadas, com limites IBGE 2024 fixos. As duas áreas operacionais de lagoas ficam fora desses totais.

Entradas, saídas, primeira urbanização e saldo líquido são medidas distintas. O gráfico de origens usa a cobertura imediatamente anterior à primeira urbanização e o acumulado de 1986–2025. Ele não muda com o filtro anual.

As tabelas estaduais auxiliares publicadas na primeira etapa permanecem em `reports/geourban_w001`. Seus totais e as origens entre extremos têm escopo próprio e não substituem os indicadores municipais do explorador.

## Reproduzir o processamento

PowerShell, dentro deste repositório (o diretório mantém o nome geoflood-rs para preservar o trabalho):

```powershell
# O ambiente existente já está pronto. Para preparar outro ambiente:
python -m venv .venv
python -m pip --python .venv install -r requirements-geourban.lock.txt

.\.venv\Scripts\python.exe -m src.acquire
.\.venv\Scripts\python.exe -m src.official_tables
.\.venv\Scripts\python.exe -m src.boundaries
.\.venv\Scripts\python.exe -m unittest tests.test_geourban tests.test_urban_trajectory tests.test_urban_pixels -q
```

Python 3.14.5; dependências fixadas. A aquisição baixa somente tabela, legenda e limites IBGE, cerca de 27,5 MB. Hashes fixos impedem troca silenciosa da fonte. O cache fica em data/raw/geourban_w001, ignorado pelo Git. Os testes essenciais GeoUrban podem ser executados sem baixar os dados.

## Validação espacial

Porto Alegre: área urbana de 13.653,36 ha em 1985 para 19.156,86 ha em 2025 (+40,31%). Primeira entrada urbana após 1985: 5.749,11 ha. A malha inteira está contida na grade exportada e nenhum pixel municipal foi excluído por lacuna temporal. Essas verificações avaliam consistência do processamento, não a acurácia temática do MapBiomas.

O pipeline distingue primeira conversão, reentrada e saldo líquido. O domínio comum exclui pixels sem classe conhecida em qualquer um dos 41 anos. A exclusão no mapa detalhado foi quantificada: 0,0176% dos pixels municipais.

O acesso aos rasters exige projeto Earth Engine habilitado. No script `scripts/geourban_gee_statewide.js`, ajuste o asset da malha IBGE no seu projeto. As três exportações produzem séries municipais, origens e total estadual para reconciliação. As séries e origens estaduais passaram nas verificações internas. A reconciliação estadual independente cobre somente 1985, com resíduo de 0,49 ha (0,000335%), incluindo as áreas operacionais de lagoas.

## Qualidade e contribuição

```powershell
python -m pip --python .venv install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m unittest tests.test_geourban tests.test_urban_trajectory tests.test_urban_pixels -q
```

O CI verifica lint, formatação e os 11 testes GeoUrban independentes de dados locais. Testes de aquisição e rasters precisam dos arquivos reais e não são substituídos por resultados simulados.

Use uma branch por alteração e descreva no PR o problema, o resultado, a validação e as limitações. Descreva a revisão realizada sem confundir testes automatizados com aprovação humana. Credenciais, `.env`, rasters e dados brutos ficam fora do Git. O `.gitignore` não remove segredos que já tenham sido commitados.

## Método

- Série única da Coleção 11, 1985–2025; classe urbana 24.
- Separar estoque anual, crescimento líquido, entradas brutas e primeira conversão. Não somar entradas anuais como se fossem pixels únicos.
- Classe anterior à primeira conversão exige trajetória raster. Origem entre extremos é outra métrica.
- Grupo agropecuário conforme legenda, mantendo agricultura, pastagem, silvicultura e mosaico separados.
- Limites IBGE 2024 fixos para comparabilidade; 497 municípios, com duas áreas operacionais de lagoas separadas.
- Cálculo em projeção equivalente adequada ao RS. Reconciliar municípios e áreas operacionais com o total raster.
- Rankings absoluto e proporcional, explicitando denominador e tratando base urbana zero como crescimento percentual indefinido.

## Escopo

O objetivo é produzir séries, conversões por origem, rankings absoluto e proporcional e mapas para os 497 municípios. Não urbano não significa rural. O produto não faz previsão nem afirma causalidade.

A malha IBGE 2024 é mantida fixa em 1985–2025: os resultados descrevem a evolução dentro desses territórios, não as divisas históricas de cada ano. Duas áreas operacionais de lagoas entram na reconciliação estadual e ficam fora dos rankings.

Documentos operacionais e o código legado GeoFlood são preservados no workspace, fora do conjunto inicial de publicação. A publicação inicial foca o pipeline GeoUrban, seus testes, fontes e resultados verificáveis.

## Fontes

Projeto MapBiomas — Coleção 11 da Série Anual de Mapas de Cobertura e Uso da Terra do Brasil, acesso em 11/11/2026: https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/ . A planilha autoriza uso público e gratuito mediante referência. Links e hashes em reports/geourban_w001/sources_manifest.json.

IBGE — Malha Municipal Digital 2024, RS, SIRGAS 2000: https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/municipio_2024/UFs/RS/ . Datas e classes referem-se às versões registradas, não a uma verdade perfeita sobre ocupação física.

## Explorador interativo local

Abra `explorer/index.html` no navegador, ou execute:

```powershell
python -m http.server 8768 --bind 127.0.0.1 --directory explorer
```

Acesse http://127.0.0.1:8768. Os dados de exibição já acompanham o explorador: 497 municípios, oito regiões intermediárias e 41 anos. Filtros atualizam mapa, série, ranking e resumo. Há comparação municipal entre 1985 e o ano escolhido, reprodução temporal e origens acumuladas de 1986–2025. As origens não variam com o filtro de ano. Os mapas municipais mostram totais, não a posição dos pixels urbanizados. Um painel separado mostra o detalhe anual por pixels onde os rasters já foram processados. Esse detalhe está disponível para os 497 municípios nos 41 anos, com zoom, deslocamento e comparação opcional com 1985. Foram verificados os 20.377 PNGs gerados a partir das nove partes da exportação estadual. A seleção também pode ser feita no próprio painel de detalhe.

Os totais da tela excluem as duas áreas operacionais de lagoas, diferindo da soma estadual que as inclui. Imagens de contexto foram removidas para manter o foco na análise. O explorador funciona sem serviços de mapas externos.

Para reconstruir os dados de exibição, coloque as exportações `GeoUrban_RS_series_v2.csv` e `GeoUrban_RS_origins_v4.csv`, a legenda oficial e a malha IBGE na pasta de dados utilizada pelo pipeline e execute `python -m src.build_explorer`. Os arquivos brutos continuam fora do Git.

Para ampliar o detalhe por pixels, execute `scripts/geourban_gee_display_rs.js` no Earth Engine, ajustando o projeto que contém o asset `RS_union_2024`. A exportação contém 41 bandas binárias a 30 m: 1 urbano, 0 outra classe conhecida e 255 sem dados no domínio comum. Se o Earth Engine dividir o resultado, obtenha todas as partes.

```powershell
.\.venv\Scripts\python.exe -m src.build_statewide_pixels caminho/parte1.tif caminho/parte2.tif --codes 4314902
# Após validar a amostra, omita --codes para processar os 497 municípios.
```

O processador verifica bandas, resolução, alinhamento, domínio comum e cobertura espacial das partes. Preserva a grade original ao recortar cada município e publica o catálogo somente após processar toda a seleção. Os PNGs categóricos usam transparência fora do município. As áreas desse painel contam centros de pixels e podem diferir ligeiramente dos totais ponderados pelas bordas nas tabelas auditadas. Laranja indica urbano no ano escolhido em locais não urbanos em 1985; não representa o acumulado de primeiras conversões. Azul indica saída da classe urbana, sem comprovar demolição.

Na grade de exibição, 52.537 de 298.470.433 pixels municipais (0,0176%) não possuem dados comparáveis nos 41 anos e aparecem como sem dados. Isso mede disponibilidade temporal, não acurácia da classificação. A maior diferença municipal entre contagem de centros de pixels e área ponderada pelas bordas foi 2,79 ha; em 2025, a diferença na soma dos 497 municípios foi 7,55 ha. Os indicadores principais preservam as tabelas auditadas.

## Publicação

O workflow `Quality and deployment` executa lint, formatação e testes. Após essas verificações passarem em um push à `main`, publica somente a pasta `explorer` no GitHub Pages. Pull requests passam pelas verificações sem disparar deploy. O código e os dados de exibição ficam no repositório. Rasters, credenciais, documentos operacionais e materiais privados de apresentação ficam fora da publicação.

O site é estático: quem consulta não precisa instalar Python ou ter acesso ao Earth Engine. Reprocessar a base exige obter as fontes e executar o pipeline novamente. A coleta não roda automaticamente a cada dia.

## Relação com o ODS 11

A consulta histórica oferece apoio à leitura do território e ao planejamento urbano, em relação com a [meta 11.3](https://sdgs.un.org/goals/goal11). O projeto não calcula o indicador oficial 11.3.1, que também exige dados populacionais, nem demonstra impacto causal ou adoção institucional.
