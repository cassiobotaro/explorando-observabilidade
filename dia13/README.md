# Dia 13 - Logs - Logs estruturados com structlog

Aplicação que escreve logs estruturados com o [structlog](https://www.structlog.org/) e os exibe na console como registros de log do OpenTelemetry. Cada argumento nomeado da chamada de log sai em um atributo do registro.

No [dia 11](../dia11/), a aplicação escreve logs com o módulo `logging` e passa os valores no parâmetro `extra`. No structlog, todo log é um dicionário. A chamada `registrador.info("dado lançado", dado_valor=4)` cria um dicionário com o texto na chave `event` e o valor na chave `dado_valor`.

A ponte do `logging` é o `LoggingHandler`. O structlog tem outra ponte, o `StructlogProcessor`, do pacote `opentelemetry-instrumentation-structlog`. O structlog passa cada dicionário por uma lista de processadores, e a ponte é o último processador da lista:

```
registrador.info(...) → merge_contextvars → TimeStamper → StructlogProcessor → LoggerProvider → SimpleLogRecordProcessor → ConsoleLogRecordExporter
```

Ao converter o dicionário em um registro de log, a ponte grava a chave `event` no campo `body`, a chave `timestamp` no campo `timestamp` e as chaves que a aplicação informou nos atributos.

Os trechos (spans) e os três logs são os do [dia 12](../dia12/). A rota `/lançar_dado` cria o trecho raiz `lançar_dado`, e a função `rolar_dado` cria o trecho filho `rolar_dado`. A rota emite dois logs por requisição:

1. `requisição recebida`, de nível `DEBUG`.
2. `dado lançado`, de nível `INFO`, quando a rolagem acontece. Quando `lados` é menor que 2, o segundo log é `dado inválido`, de nível `ERROR`, e a rota responde com o código 400.

Três detalhes diferem dos dias anteriores:

- A rota vincula o número de lados à requisição com `bound_contextvars`, e nenhuma chamada de log o informa.
- Os atributos se chamam `dado_lados` e `dado_valor`, e não `dado.lados` e `dado.valor`, porque um argumento nomeado em Python não pode ter ponto. Para gravar um atributo com ponto, passe um dicionário: `registrador.info("dado lançado", **{"dado.valor": rolagem})`.
- Com o `ReturnLoggerFactory`, o structlog não imprime os logs. Tudo o que aparece na console sai dos exportadores.

## Como rodar

Para rodar a aplicação, a partir da raiz do repositório, utilize o comando:

```sh
uv run python dia13/app.py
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

A aplicação escreve registros de log e trechos na mesma saída. Os comandos abaixo separam os dois pelo campo `body`, que só o registro de log tem.

## Notas:

_Onde ficam os argumentos nomeados da chamada de log?_

O comando abaixo mostra o texto, a severidade e os atributos dos logs `dado lançado`:

```sh
uv run python dia13/app.py | jq -c 'select(.body == "dado lançado") | {corpo: .body, severidade: .severity_text, atributos: .attributes}'
```

Saída:

```json
{"corpo":"dado lançado","severidade":"INFO","atributos":{"dado_valor":4,"dado_lados":6}}
{"corpo":"dado lançado","severidade":"INFO","atributos":{"dado_valor":18,"dado_lados":20}}
```

O texto da chamada sai em `body`, e o argumento `dado_valor` sai em um atributo com o mesmo nome. O texto é igual nas duas requisições, e os valores que mudam ficam nos atributos, como no dia 11.

A lista de processadores não tem um processador de nível. A ponte tira a severidade do nome do método que a aplicação chamou: `info` vira `INFO`, e `debug` vira `DEBUG`. Os números de `severity_number` são os da tabela do dia 11.

_De onde vem o atributo `dado_lados`?_

A chamada do log `dado lançado` só informa `dado_valor`, e as outras duas chamadas não informam nenhum argumento nomeado. O comando abaixo mostra o atributo `dado_lados` de todos os logs:

```sh
uv run python dia13/app.py | jq -c 'select(.body) | {corpo: .body, lados: .attributes.dado_lados}'
```

Saída:

```json
{"corpo":"requisição recebida","lados":6}
{"corpo":"dado lançado","lados":6}
{"corpo":"requisição recebida","lados":20}
{"corpo":"dado lançado","lados":20}
{"corpo":"requisição recebida","lados":1}
{"corpo":"dado inválido","lados":1}
```

A rota chama `bound_contextvars(dado_lados=lados)` uma vez, e o processador `merge_contextvars` copia a chave `dado_lados` para o dicionário de cada log emitido dentro do bloco `with`. O log `dado lançado` sai de `rolar_dado`, uma função que não vincula nada e ainda assim emite o log com o atributo.

O `bound_contextvars` desfaz o vínculo na saída do bloco `with`, e cada requisição sai com o próprio valor. Nos dias 11 e 12, a aplicação repete `extra={"dado.lados": lados}` em cada chamada de log.

_De onde vem o campo `timestamp`?_

```sh
uv run python dia13/app.py | jq -c 'select(.body) | {corpo: .body, emitido: .timestamp, observado: .observed_timestamp}'
```

Saída da primeira requisição:

```json
{"corpo":"requisição recebida","emitido":"2026-12-02T15:50:48.494521Z","observado":"2026-12-02T15:50:48.494659Z"}
{"corpo":"dado lançado","emitido":"2026-12-02T15:50:48.495576Z","observado":"2026-12-02T15:50:48.495600Z"}
```

O processador `TimeStamper` grava o instante do log na chave `timestamp` do dicionário, e a ponte copia esse instante para o campo `timestamp`. O campo `observed_timestamp` guarda o instante em que a ponte converteu o dicionário.

O `logging` grava o horário em todo registro, mas o structlog só o grava quando a lista tem o `TimeStamper`. Sem o `TimeStamper`, a ponte exporta o registro de log com `timestamp` nulo.

_Os logs do structlog saem ligados ao rastro?_

O comando abaixo é o do dia 12 e mostra o rastro e o trecho de cada log:

```sh
uv run python dia13/app.py | jq -c 'if .body then {log: .body, rastro: .trace_id, emitido_em: .span_id} else {trecho: .name, rastro: .context.trace_id, id: .context.span_id} end'
```

Saída da primeira requisição:

```json
{"log":"requisição recebida","rastro":"0x354115759e9c759e6d8459258cad34e9","emitido_em":"0xa27726074d66416d"}
{"log":"dado lançado","rastro":"0x354115759e9c759e6d8459258cad34e9","emitido_em":"0xaa79c82c765918dc"}
{"trecho":"rolar_dado","rastro":"0x354115759e9c759e6d8459258cad34e9","id":"0xaa79c82c765918dc"}
{"trecho":"lançar_dado","rastro":"0x354115759e9c759e6d8459258cad34e9","id":"0xa27726074d66416d"}
```

Os dois logs têm o `rastro` dos dois trechos, e o `emitido_em` de cada log é o `id` do trecho em que a aplicação o emitiu. A ponte do structlog lê o contexto atual ao converter o dicionário, como a ponte do `logging` faz no dia 12, e nenhuma linha do código liga os logs aos rastros.

_O que a ponte grava quando o log vem de uma exceção?_

A rota trata a exceção `DadoInvalido` e chama `registrador.exception("dado inválido")`:

```sh
uv run python dia13/app.py | jq 'select(.severity_text == "ERROR") | {corpo: .body, numero: .severity_number, lados: .attributes.dado_lados, tipo: .attributes."exception.type", mensagem: .attributes."exception.message"}'
```

Saída:

```json
{
  "corpo": "dado inválido",
  "numero": 17,
  "lados": 1,
  "tipo": "DadoInvalido",
  "mensagem": "o dado precisa de pelo menos 2 lados, recebeu 1"
}
```

O método `exception` do structlog emite o log pelo método `error` e grava no dicionário a chave `exc_info`, que marca que a aplicação está tratando uma exceção. A ponte lê a exceção e a grava nos atributos `exception.type`, `exception.message` e `exception.stacktrace`, os mesmos nomes do dia 11. O atributo `dado_lados` também sai no log do erro, porque a rota emite o log dentro do bloco `with`.
