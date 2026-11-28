# Dia 9 - Rastros - Trace simples

Aplicação que cria manualmente um rastro (trace) com dois trechos (spans) e os exibe na console.

Um rastro registra o caminho que uma requisição percorre dentro da aplicação. Cada etapa desse caminho é um trecho, que guarda um nome, o instante de início, o instante de fim e atributos. Uma métrica agrega várias requisições em um número. Um rastro descreve uma única requisição.

Três campos ligam os trechos entre si:

- **`trace_id`**: identifica o rastro. Todos os trechos de uma mesma requisição têm o mesmo `trace_id`.
- **`span_id`**: identifica o trecho.
- **`parent_id`**: guarda o `span_id` do trecho pai. O trecho raiz, que inicia o rastro, tem `parent_id` nulo.

Nesta aplicação, a rota `/lançar_dado` cria o trecho raiz `lançar_dado` e chama a função `rolar_dado`. A função `rolar_dado` cria o trecho filho `rolar_dado` e grava nele o atributo `dado.valor`, com o valor da rolagem.

Nos dias anteriores, o leitor de métricas exportava a cada 10 segundos. Aqui não há intervalo. O `SimpleSpanProcessor` entrega cada trecho ao `ConsoleSpanExporter` assim que o trecho termina.

## Como rodar

Para rodar a aplicação, a partir da raiz do repositório, utilize o comando:

```sh
uv run python dia9/app.py
```

Para acessar a rota de lançamentos de dados:

```sh
curl localhost:8080/lançar_dado
```

A cada requisição, a aplicação imprime dois trechos na console.

## Notas:

_Como ver que os dois trechos pertencem ao mesmo rastro?_

O comando abaixo reduz cada trecho ao nome e aos três campos de ligação:

```sh
uv run python dia9/app.py | jq '{nome: .name, rastro: .context.trace_id, trecho: .context.span_id, pai: .parent_id}'
```

Saída de uma requisição:

```json
{
  "nome": "rolar_dado",
  "rastro": "0xa8000d9b6db8cf4d68bf4773a3612d2d",
  "trecho": "0x41d9b2a3a93c7a0f",
  "pai": "0xc510a697dfb5cb9b"
}
{
  "nome": "lançar_dado",
  "rastro": "0xa8000d9b6db8cf4d68bf4773a3612d2d",
  "trecho": "0xc510a697dfb5cb9b",
  "pai": null
}
```

Os dois trechos têm o mesmo `rastro`, e o `pai` de `rolar_dado` é o `trecho` de `lançar_dado`. Uma nova requisição gera um novo `rastro`.

O trecho filho aparece antes do pai porque termina antes. O trecho `rolar_dado` termina dentro de `lançar_dado`, e o `SimpleSpanProcessor` só entrega um trecho ao exportador depois que o trecho termina.

_Como ver o valor da rolagem?_

O atributo `dado.valor` existe apenas no trecho `rolar_dado`, então o comando seleciona o trecho pelo nome:

```sh
uv run python dia9/app.py | jq 'select(.name == "rolar_dado") | {rolagem: .attributes."dado.valor"}'
```

_Quando cada trecho iniciou e terminou?_

```sh
uv run python dia9/app.py | jq '{nome: .name, inicio: .start_time, fim: .end_time}'
```

Saída de uma requisição:

```json
{
  "nome": "rolar_dado",
  "inicio": "2026-11-28T22:16:33.294814Z",
  "fim": "2026-11-28T22:16:33.294870Z"
}
{
  "nome": "lançar_dado",
  "inicio": "2026-11-28T22:16:33.294678Z",
  "fim": "2026-11-28T22:16:33.295354Z"
}
```

O intervalo de `rolar_dado` fica dentro do intervalo de `lançar_dado`. O pai inicia antes do filho e termina depois dele.
