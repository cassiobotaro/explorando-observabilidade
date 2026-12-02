# Dia 12 - Logs - Correlação com rastros

Aplicação que emite logs dentro de trechos (spans) e mostra que cada registro de log sai com o `trace_id` e o `span_id` do trecho em que a aplicação o emitiu.

No [dia 11](../dia11/), a aplicação não criava trechos, e os campos `trace_id` e `span_id` dos registros de log saíam zerados. Esta aplicação junta o dia 11 com o [dia 9](../dia9/). A rota `/lançar_dado` cria o trecho raiz `lançar_dado`, e a função `rolar_dado` cria o trecho filho `rolar_dado`. As chamadas de log são as mesmas do dia 11.

Nenhuma linha do código liga os logs aos rastros. Quando a ponte converte um registro do `logging`, ela lê o contexto atual, e o SDK copia do trecho ativo nesse contexto o `trace_id` e o `span_id` do registro de log. A aplicação só precisa emitir o log dentro de um trecho.

Cada um dos dois campos responde a uma pergunta sobre o log:

- O `trace_id` diz a qual requisição o log pertence.
- O `span_id` diz em qual etapa da requisição a aplicação emitiu o log.

A rota emite dois logs por requisição:

1. `requisição recebida`, de nível `DEBUG`, dentro do trecho `lançar_dado`.
2. `dado lançado`, de nível `INFO`, dentro do trecho `rolar_dado`. Quando `lados` é menor que 2, a função `rolar_dado` lança a exceção `DadoInvalido`, e a rota emite o log `dado inválido`, de nível `ERROR`, dentro do trecho `lançar_dado`. A rota responde com o código 400.

## Como rodar

Para rodar a aplicação, a partir da raiz do repositório, utilize o comando:

```sh
uv run python dia12/app.py
```

Para lançar um dado de 6 lados:

```sh
curl localhost:8080/lançar_dado
```

Para pedir um dado que não existe:

```sh
curl "localhost:8080/lançar_dado?lados=1"
```

A aplicação escreve registros de log e trechos na mesma saída. Os comandos abaixo separam os dois pelo campo `body`, que só o registro de log tem.

## Notas:

_Como ver que os logs e os trechos pertencem ao mesmo rastro?_

O registro de log guarda o identificador do rastro em `trace_id`, e o trecho o guarda em `context.trace_id`. O comando abaixo mostra os dois lado a lado:

```sh
uv run python dia12/app.py | jq -c 'if .body then {log: .body, rastro: .trace_id} else {trecho: .name, rastro: .context.trace_id} end'
```

Saída da requisição do dado de 6 lados:

```json
{"log":"requisição recebida","rastro":"0xbe44fb5b5ada1ceb07eca51a8395b1d5"}
{"log":"dado lançado","rastro":"0xbe44fb5b5ada1ceb07eca51a8395b1d5"}
{"trecho":"rolar_dado","rastro":"0xbe44fb5b5ada1ceb07eca51a8395b1d5"}
{"trecho":"lançar_dado","rastro":"0xbe44fb5b5ada1ceb07eca51a8395b1d5"}
```

Os dois logs e os dois trechos têm o mesmo `rastro`. Uma nova requisição gera um novo `rastro`, e os logs dela saem com o novo valor.

Os logs aparecem antes dos trechos em que a aplicação os emitiu. O `SimpleLogRecordProcessor` entrega o registro no instante do log, e o `SimpleSpanProcessor` só entrega o trecho depois que o trecho termina.

_Em qual trecho a aplicação emitiu cada log?_

O campo `span_id` do registro de log guarda o identificador do trecho ativo no instante do log:

```sh
uv run python dia12/app.py | jq -c 'if .body then {log: .body, emitido_em: .span_id} else {trecho: .name, id: .context.span_id, pai: .parent_id} end'
```

Saída da requisição do dado de 6 lados:

```json
{"log":"requisição recebida","emitido_em":"0xde8df0c020a4f088"}
{"log":"dado lançado","emitido_em":"0x1825efbec1abc42d"}
{"trecho":"rolar_dado","id":"0x1825efbec1abc42d","pai":"0xde8df0c020a4f088"}
{"trecho":"lançar_dado","id":"0xde8df0c020a4f088","pai":null}
```

O `emitido_em` do log `requisição recebida` é o `id` do trecho `lançar_dado`, e o `emitido_em` do log `dado lançado` é o `id` do trecho `rolar_dado`. Os dois logs pertencem ao mesmo rastro, mas cada um aponta para a etapa em que aconteceu.

_Como partir de um log de erro e chegar ao trecho que falhou?_

O comando abaixo seleciona os logs de severidade `ERROR` e os trechos de status `ERROR`:

```sh
uv run python dia12/app.py | jq -c 'select(.severity_text == "ERROR" or .status.status_code == "ERROR") | if .body then {log: .body, rastro: .trace_id, emitido_em: .span_id} else {trecho: .name, rastro: .context.trace_id, id: .context.span_id, status: .status.description} end'
```

Saída da requisição com `lados=1`:

```json
{"trecho":"rolar_dado","rastro":"0xaf912a1525ed08f52662f478711b6fd5","id":"0xc46266684a1f074e","status":"DadoInvalido: o dado precisa de pelo menos 2 lados, recebeu 1"}
{"log":"dado inválido","rastro":"0xaf912a1525ed08f52662f478711b6fd5","emitido_em":"0x9d368d66c5416535"}
{"trecho":"lançar_dado","rastro":"0xaf912a1525ed08f52662f478711b6fd5","id":"0x9d368d66c5416535","status":"dado inválido"}
```

Os dois trechos da requisição têm o mesmo `rastro` do log, e o status de cada trecho mostra que a falha começou em `rolar_dado`.

O `emitido_em` do log é o `id` de `lançar_dado`, e não o de `rolar_dado`. A exceção atravessa o bloco `with` de `rolar_dado` e encerra esse trecho. Quando a rota trata a exceção e emite o log, o trecho ativo voltou a ser `lançar_dado`. O `span_id` de um log diz onde a aplicação escreveu o log, que nem sempre é onde o erro aconteceu.

Os dois sinais guardam a exceção. O trecho `rolar_dado` a guarda no evento `exception`, como no [dia 10](../dia10/), e o log `dado inválido` a guarda nos atributos `exception.type`, `exception.message` e `exception.stacktrace`, como no [dia 11](../dia11/).

_Os logs e os trechos saem com o mesmo nome de serviço?_

```sh
uv run python dia12/app.py | jq -c '{sinal: (if .body then "log" else "trecho" end), servico: .resource.attributes."service.name"}'
```

Saída da requisição do dado de 6 lados:

```json
{"sinal":"log","servico":"lançador-de-dados"}
{"sinal":"log","servico":"lançador-de-dados"}
{"sinal":"trecho","servico":"lançador-de-dados"}
{"sinal":"trecho","servico":"lançador-de-dados"}
```

O `TracerProvider` e o `LoggerProvider` recebem o mesmo recurso, então os dois sinais saem com o mesmo `service.name`. Sem o recurso, os dois sairiam com `unknown_service:python`.
