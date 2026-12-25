# Explorando Observabilidade

🔭 Explorando e tomando notas sobre o mundo de observabilidade com Open Telemetry.

| Dia | Título                                                      |
| --: | :---------------------------------------------------------- |
|   1 | [otel + fastapi](./dia1/)                                   |
|   2 | [Métrica personalizada](./dia2/)                            |
|   3 | [Métricas - Contadores](./dia3/)                            |
|   4 | [Métricas - Contadores UpDown](./dia4/)                     |
|   5 | [Métricas - Histogramas](./dia5/)                           |
|   6 | [Métricas - Contadores Observáveis (Async)](./dia6/)        |
|   7 | [Métricas - Contadores UpDown Observáveis (Async)](./dia7/) |
|   8 | [Métricas - Gauges Observáveis (Async)](./dia8/)            |
|   9 | [Rastros - Trace simples](./dia9/)                          |
|  10 | [Rastros - Trace mais complexo](./dia10/)                   |
|  11 | [Logs - Ponte com o logging](./dia11/)                      |
|  12 | [Logs - Correlação com rastros](./dia12/)                   |
|  13 | [Logs - Logs estruturados com structlog](./dia13/)          |

Extras:
- Recomendo assistir a [playlist](https://www.youtube.com/playlist?list=PLOQgLBuj2-3IL2SzHv1CHaBBHJEvHZE0m) sobre Observabilidade e Open Telemetry do [@dunossauro](https://github.com/dunossauro).

## Pré-requisitos

- [Python](https://www.python.org/) - Linguagem de programação utilizada nos exemplos
- [uv](https://docs.astral.sh/uv/) - Gerenciador de pacotes e ambientes Python extremamente rápido
- [jq](https://jqlang.github.io/jq/) - Processador de JSON via linha de comando

## Instalação

### 1. Instalar o uv

O [uv](https://github.com/astral-sh/uv) é um gerenciador de pacotes Python escrito em Rust, extremamente rápido e moderno.

**Linux/macOS:**
```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Para outras opções de instalação, consulte a [documentação oficial](https://docs.astral.sh/uv/getting-started/installation/).

### 2. Instalar as dependências do projeto

Após instalar o uv, clone o repositório e instale as dependências:

```sh
# Clone o repositório
git clone <url-do-repositorio>
cd explorando-observabilidade

# Sincroniza as dependências do projeto
uv sync
```

O comando `uv sync` irá:
- Criar automaticamente um ambiente virtual (`.venv`)
- Instalar todas as dependências especificadas no `pyproject.toml`
- Garantir que o lock file (`uv.lock`) esteja atualizado

### 3. Executar os exemplos

Para executar qualquer exemplo, você pode usar:

```sh
# Usando uv run (recomendado - executa no ambiente virtual automaticamente)
uv run python dia1/app.py

# Ou ativando o ambiente virtual manualmente
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows
python dia1/app.py
```

Para mais informações sobre o uv, consulte:
- [Documentação oficial do uv](https://docs.astral.sh/uv/)
- [Guia de início rápido](https://docs.astral.sh/uv/getting-started/)
- [Gerenciamento de projetos com uv](https://docs.astral.sh/uv/guides/projects/)

## Ideias futuras

Próximos dias, nesta ordem:

- Métricas - Visões (Views): renomear métricas, filtrar atributos e mudar os buckets de um histograma
- Rastros - Sampling (`TraceIdRatioBased` e `ParentBased`)
- Resource: `service.name` e atributos de ambiente
- Baggage: propagar dados de negócio junto com o contexto
- Coletor otel com Docker e exportação OTLP de métricas, rastros e logs
- Processors do coletor otel, com carga gerada pelo TelemetryGen
- Visualizar com o coletor otel enviando para:
  - [Prometheus](https://prometheus.io/) para métricas
  - [Jaeger](https://www.jaegertracing.io/) para rastros
- Visualizar no ecossistema Victoria, com os dados chegando pelo coletor otel via OTLP:
  - [VictoriaMetrics](https://docs.victoriametrics.com/) para métricas
  - [VictoriaLogs](https://docs.victoriametrics.com/victorialogs/) para logs
  - [VictoriaTraces](https://docs.victoriametrics.com/victoriatraces/) para rastros
- Rastros distribuídos: clientes HTTP (`httpx`) e propagação de contexto entre serviços
- Rastros de banco de dados
- Instrumentação automática (zero-code) com `opentelemetry-instrument`

Depois:

- Tracetest
- logfire
- [OTel Weaver](https://opentelemetry.io/blog/2025/otel-weaver/)
- [Grafana](https://grafana.com/oss/grafana/) como painel único para métricas, logs e rastros
- [OBI (OpenTelemetry eBPF Instrumentation)](https://opentelemetry.io/docs/zero-code/obi/): instrumentação via eBPF, sem mexer no código
- [SigNoz](https://signoz.io/) como solução integrada, para comparar
- Profiles: o sinal de profiling contínuo do OpenTelemetry, visualizado no [Pyroscope](https://github.com/grafana/pyroscope)
