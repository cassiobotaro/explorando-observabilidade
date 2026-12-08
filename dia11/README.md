# Dia 11 - Logs - Ponte com o logging

Aplicação que escreve logs com o módulo `logging` do Python e os exibe na console como registros de log do OpenTelemetry.

Um log registra um acontecimento em um instante, com um texto, um horário e uma severidade. Uma métrica agrega várias requisições em um número, e um rastro descreve o caminho de uma requisição. Um log descreve um ponto desse caminho com as palavras de quem escreveu o código.

Nas métricas e nos rastros, o código da aplicação chama a API do OpenTelemetry. Nos logs, a aplicação continua chamando a biblioteca de log que já usa, e uma **ponte** (bridge) leva os registros até o OpenTelemetry. Em Python, a ponte é o `LoggingHandler` do pacote `opentelemetry-instrumentation-logging`, um handler do módulo `logging`. A ponte converte cada registro do `logging` em um registro de log do OpenTelemetry e o entrega ao SDK.

Depois da ponte, o log percorre as mesmas peças que um trecho percorre no [dia 9](../dia9/):

```
registrador.info(...) → LoggingHandler → LoggerProvider → SimpleLogRecordProcessor → ConsoleLogRecordExporter
```

O `SimpleLogRecordProcessor` entrega cada registro ao `ConsoleLogRecordExporter` assim que a aplicação emite o log. A aplicação não imprime o texto do log por outro caminho. Tudo o que aparece na console sai do exportador.

Nesta aplicação, a rota `/lançar_dado` recebe o parâmetro `lados`, que vale 6 quando a requisição não o informa. A rota emite dois logs por requisição:

1. `requisição recebida`, de nível `DEBUG`.
2. `dado lançado`, de nível `INFO`, quando a rolagem acontece. Quando `lados` é menor que 2, o segundo log é `dado inválido`, de nível `ERROR`, e a rota responde com o código 400.

Dois detalhes da versão atual do OpenTelemetry para Python aparecem nos imports:

- Os módulos de logs se chamam `opentelemetry.logs` e `opentelemetry.sdk.logs` desde a versão 1.46.0. Os nomes antigos, com sublinhado (`opentelemetry._logs` e `opentelemetry.sdk._logs`), estão depreciados e emitem um aviso que indica os nomes novos.
- O `LoggingHandler` vem do pacote `opentelemetry-instrumentation-logging`. O pacote `opentelemetry-sdk` tinha uma classe com o mesmo nome, que a versão 1.46.0 removeu.

## Como rodar

Para rodar a aplicação, a partir da raiz do repositório, utilize o comando:

```sh
uv run python dia11/app.py
```

Para lançar um dado de 6 lados:

```sh
curl localhost:8080/lançar_dado
```

Para lançar um dado de 20 lados:

```sh
curl "localhost:8080/lançar_dado?lados=20"
```

Para pedir um dado que não existe:

```sh
curl "localhost:8080/lançar_dado?lados=1"
```

As saídas abaixo são das três requisições, feitas nessa ordem.

## Notas:

_Quais campos descrevem um registro de log?_

O comando abaixo reduz cada registro ao texto, à severidade e ao horário:

```sh
uv run python dia11/app.py | jq -c '{corpo: .body, severidade: .severity_text, numero: .severity_number, instante: .timestamp}'
```

Saída:

```json
{"corpo":"requisição recebida","severidade":"DEBUG","numero":5,"instante":"2026-12-02T11:42:51.481974Z"}
{"corpo":"dado lançado","severidade":"INFO","numero":9,"instante":"2026-12-02T11:42:51.482825Z"}
{"corpo":"requisição recebida","severidade":"DEBUG","numero":5,"instante":"2026-12-02T11:42:51.499905Z"}
{"corpo":"dado lançado","severidade":"INFO","numero":9,"instante":"2026-12-02T11:42:51.500477Z"}
{"corpo":"requisição recebida","severidade":"DEBUG","numero":5,"instante":"2026-12-02T11:42:51.520747Z"}
{"corpo":"dado inválido","severidade":"ERROR","numero":17,"instante":"2026-12-02T11:42:51.521330Z"}
```

O campo `body` guarda o texto do log. A severidade aparece em dois campos: `severity_text` guarda o nome, e `severity_number` guarda um número que cresce com a gravidade.

_Como ver só os logs a partir de uma severidade?_

O filtro compara o campo `severity_number`. A ponte converte os níveis do `logging` assim:

| Nível no `logging` | `severity_text` | `severity_number` |
| :----------------- | :-------------- | ----------------: |
| `DEBUG`            | `DEBUG`         |                 5 |
| `INFO`             | `INFO`          |                 9 |
| `WARNING`          | `WARN`          |                13 |
| `ERROR`            | `ERROR`         |                17 |
| `CRITICAL`         | `FATAL`         |                21 |

Os nomes `WARNING` e `CRITICAL` mudam para `WARN` e `FATAL`, que são os nomes que o OpenTelemetry usa.

O comando abaixo descarta os logs `DEBUG`:

```sh
uv run python dia11/app.py | jq -c 'select(.severity_number >= 9) | {corpo: .body, severidade: .severity_text}'
```

Saída:

```json
{"corpo":"dado lançado","severidade":"INFO"}
{"corpo":"dado lançado","severidade":"INFO"}
{"corpo":"dado inválido","severidade":"ERROR"}
```

_Como guardar um valor no log sem escrevê-lo no texto?_

A aplicação passa os valores no parâmetro `extra` do `logging`, e a ponte grava cada chave de `extra` como um atributo do registro. O comando abaixo seleciona os registros que têm o atributo `dado.valor`:

```sh
uv run python dia11/app.py | jq -c 'select(.attributes."dado.valor" != null) | {lados: .attributes."dado.lados", rolagem: .attributes."dado.valor"}'
```

Saída:

```json
{"lados":6,"rolagem":2}
{"lados":20,"rolagem":13}
```

O texto `dado lançado` é igual nas duas requisições, e os valores que mudam ficam nos atributos. Assim o filtro encontra a rolagem pelo nome do atributo e não precisa interpretar o texto.

_O que a ponte grava quando o log vem de uma exceção?_

A rota trata a exceção `DadoInvalido` e chama `registrador.exception`, que emite um log `ERROR` com a exceção anexada. A ponte grava a exceção em três atributos:

```sh
uv run python dia11/app.py | jq 'select(.severity_text == "ERROR") | {corpo: .body, tipo: .attributes."exception.type", mensagem: .attributes."exception.message"}'
```

Saída:

```json
{
  "corpo": "dado inválido",
  "tipo": "DadoInvalido",
  "mensagem": "o dado precisa de pelo menos 2 lados, recebeu 1"
}
```

O terceiro atributo, `exception.stacktrace`, traz a pilha de chamadas completa. Os três nomes são os mesmos dos atributos do evento `exception` que o [dia 10](../dia10/) mostra em um trecho.

_Qual a diferença entre `timestamp` e `observed_timestamp`?_

```sh
uv run python dia11/app.py | jq -c '{corpo: .body, emitido: .timestamp, observado: .observed_timestamp}'
```

Saída da primeira requisição:

```json
{"corpo":"requisição recebida","emitido":"2026-12-02T11:42:51.481974Z","observado":"2026-12-02T11:42:51.482183Z"}
{"corpo":"dado lançado","emitido":"2026-12-02T11:42:51.482825Z","observado":"2026-12-02T11:42:51.482909Z"}
```

O campo `timestamp` guarda o instante em que o `logging` criou o registro. O campo `observed_timestamp` guarda o instante em que a ponte converteu o registro. Como a ponte roda dentro da própria aplicação, os dois horários ficam a menos de 1 ms um do outro.

_Por que `trace_id` e `span_id` estão zerados?_

```sh
uv run python dia11/app.py | jq -c '{corpo: .body, rastro: .trace_id, trecho: .span_id}'
```

Saída da primeira requisição:

```json
{"corpo":"requisição recebida","rastro":"0x00000000000000000000000000000000","trecho":"0x0000000000000000"}
{"corpo":"dado lançado","rastro":"0x00000000000000000000000000000000","trecho":"0x0000000000000000"}
```

Todo registro de log tem os campos `trace_id` e `span_id`, que apontam para o trecho ativo no momento do log. Esta aplicação não cria trechos, então nenhum trecho está ativo e os dois campos saem zerados.
