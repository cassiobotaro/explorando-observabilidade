# Dia 10 - Rastros - Trace mais complexo

Aplicação que cria um rastro (trace) com cinco trechos (spans) em três níveis, com atributos, eventos e status de erro.

O [dia 9](../dia9/) criou um rastro com um trecho pai e um trecho filho. Esta aplicação simula o pedido de uma lanchonete e acrescenta quatro elementos ao rastro:

- **Trechos irmãos e netos**: um trecho pode ter vários filhos, e um filho pode ter os próprios filhos. O rastro vira uma árvore.
- **Eventos**: um evento marca um instante dentro de um trecho. O evento tem nome e horário, mas não tem duração.
- **Status**: todo trecho termina com um status, que é `UNSET`, `OK` ou `ERROR`. O status `UNSET` é o padrão.
- **Recurso (resource)**: descreve quem produz a telemetria. O atributo `service.name` do recurso dá nome ao serviço, e o SDK anexa o recurso a todos os trechos.

A rota `/pedido` cria o trecho raiz `processar_pedido` e executa três etapas. Cada etapa cria um trecho filho:

1. `consultar_estoque` compara a quantidade pedida com o estoque, fixo em 5 unidades.
2. `cobrar_pagamento` chama `autorizar_cartao`, que cria um trecho neto. Depois grava os eventos `pagamento.autorizado` e `recibo.emitido`.
3. `enviar_confirmacao` encerra o pedido.

Quando a quantidade pedida passa de 5, `consultar_estoque` lança a exceção `EstoqueInsuficiente`. A rota responde com o código 409 e não executa as outras duas etapas.

## Como rodar

Para rodar a aplicação, a partir da raiz do repositório, utilize o comando:

```sh
uv run python dia10/app.py
```

Para fazer um pedido que cabe no estoque:

```sh
curl "localhost:8080/pedido?quantidade=2"
```

Para fazer um pedido maior que o estoque:

```sh
curl "localhost:8080/pedido?quantidade=9"
```

## Notas:

_Como ver a árvore de trechos?_

O comando abaixo reduz cada trecho ao nome, ao `span_id` e ao `parent_id`:

```sh
uv run python dia10/app.py | jq -c '{nome: .name, trecho: .context.span_id, pai: .parent_id}'
```

Saída do pedido com `quantidade=2`:

```json
{"nome":"consultar_estoque","trecho":"0xe06aebae50b4d16d","pai":"0x26aa0602f7a479ac"}
{"nome":"autorizar_cartao","trecho":"0xc4dda5a20ee91dac","pai":"0x1c6e59b83c3ee7a3"}
{"nome":"cobrar_pagamento","trecho":"0x1c6e59b83c3ee7a3","pai":"0x26aa0602f7a479ac"}
{"nome":"enviar_confirmacao","trecho":"0xcb22ac8ca2eaca6f","pai":"0x26aa0602f7a479ac"}
{"nome":"processar_pedido","trecho":"0x26aa0602f7a479ac","pai":null}
```

O campo `pai` de cada trecho aponta para o `trecho` de outra linha. Seguindo esses apontamentos, a árvore é:

```
processar_pedido
├── consultar_estoque
├── cobrar_pagamento
│   └── autorizar_cartao
└── enviar_confirmacao
```

O `SimpleSpanProcessor` entrega cada trecho quando o trecho termina. Por isso `autorizar_cartao` aparece antes de `cobrar_pagamento`, e a raiz `processar_pedido` aparece por último.

_Quanto tempo cada trecho durou?_

O trecho guarda o início e o fim, mas não a duração. A função `ms` do comando abaixo converte um horário em milissegundos, e o filtro subtrai o início do fim:

```sh
uv run python dia10/app.py | jq -c 'def ms: (.[:19] + "Z" | fromdate) * 1000 + (.[20:26] | tonumber) / 1000; {nome: .name, duracao_ms: ((.end_time | ms) - (.start_time | ms) | round)}'
```

Saída do pedido com `quantidade=2`:

```json
{"nome":"consultar_estoque","duracao_ms":50}
{"nome":"autorizar_cartao","duracao_ms":200}
{"nome":"cobrar_pagamento","duracao_ms":251}
{"nome":"enviar_confirmacao","duracao_ms":100}
{"nome":"processar_pedido","duracao_ms":404}
```

A duração de um trecho inclui a duração dos filhos. Dos 251 ms de `cobrar_pagamento`, 200 ms são de `autorizar_cartao`. Os 404 ms de `processar_pedido` cobrem as três etapas, que somam 401 ms.

_Como ver os eventos de um trecho?_

O comando seleciona os trechos que têm eventos e mostra o nome e o horário de cada evento:

```sh
uv run python dia10/app.py | jq -c 'select(.events != []) | {nome: .name, eventos: [.events[] | {nome: .name, instante: .timestamp}]}'
```

Saída do pedido com `quantidade=2`:

```json
{"nome":"cobrar_pagamento","eventos":[{"nome":"pagamento.autorizado","instante":"2026-11-29T15:43:10.196677Z"},{"nome":"recibo.emitido","instante":"2026-11-29T15:43:10.246891Z"}]}
```

Os dois eventos estão a 50 ms um do outro, o tempo que `cobrar_pagamento` leva para emitir o recibo.

_O que muda no rastro quando o pedido falha?_

O comando mostra o status de cada trecho:

```sh
uv run python dia10/app.py | jq -c '{nome: .name, status: .status}'
```

Saída do pedido com `quantidade=9`:

```json
{"nome":"consultar_estoque","status":{"status_code":"ERROR","description":"EstoqueInsuficiente: pedido de 9, disponível 5"}}
{"nome":"processar_pedido","status":{"status_code":"ERROR","description":"estoque insuficiente"}}
```

O rastro tem só dois trechos, porque a rota parou em `consultar_estoque`. Os trechos do pedido com `quantidade=2` terminam todos com status `UNSET`.

Os dois status `ERROR` têm origens diferentes:

- Em `consultar_estoque`, a exceção atravessa o bloco `with` do trecho. O `start_as_current_span` marca o status como `ERROR` e escreve a descrição a partir da exceção.
- Em `processar_pedido`, a rota trata a exceção, então nada atravessa o bloco `with`. O status de um filho não sobe para o pai. A rota chama `set_status` para marcar o erro, com a descrição que ela escolhe.

O `start_as_current_span` também grava a exceção como um evento chamado `exception`:

```sh
uv run python dia10/app.py | jq 'select(.name == "consultar_estoque") | .events[] | {evento: .name, tipo: .attributes."exception.type", mensagem: .attributes."exception.message"}'
```

Saída do pedido com `quantidade=9`:

```json
{
  "evento": "exception",
  "tipo": "__main__.EstoqueInsuficiente",
  "mensagem": "pedido de 9, disponível 5"
}
```

O evento traz ainda o atributo `exception.stacktrace`, com a pilha de chamadas completa.

_Como ver o nome do serviço?_

```sh
uv run python dia10/app.py | jq -c '{nome: .name, servico: .resource.attributes."service.name"}'
```

Todos os trechos saem com o serviço `lanchonete`, definido no recurso. No dia 9, que não define recurso, o valor é `unknown_service:python`.
