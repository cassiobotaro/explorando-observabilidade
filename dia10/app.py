import time

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from opentelemetry import trace
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from opentelemetry.trace import StatusCode

# Quantidade de pães de queijo que a lanchonete tem para vender.
# O valor é fixo: um pedido não reduz o estoque, então a mesma requisição
# sempre gera o mesmo rastro.
ESTOQUE_DISPONIVEL = 5

PRECO_UNITARIO = 7.5

# Atrasos arbitrários que simulam o trabalho de cada etapa.
# São diferentes entre si só para cada trecho ter uma duração fácil de reconhecer.
ATRASO_ESTOQUE_S = 0.05
ATRASO_CARTAO_S = 0.2
ATRASO_RECIBO_S = 0.05
ATRASO_CONFIRMACAO_S = 0.1


class EstoqueInsuficiente(Exception):
    pass


# O recurso descreve quem produz a telemetria, e o SDK o anexa a todos os trechos.
# Sem o atributo service.name, o SDK preenche o nome do serviço com "unknown_service:python".
recurso = Resource.create({SERVICE_NAME: "lanchonete"})

# Cria um novo exportador de trechos (spans) para stdout (console, no nosso caso)
exportador_trechos = ConsoleSpanExporter()

# SimpleSpanProcessor entrega cada trecho ao exportador no instante em que o trecho termina,
# por isso o trecho aparece na console logo após a requisição.
# Fora de uma demonstração, o BatchSpanProcessor é o mais indicado: ele acumula os trechos
# e os exporta em lotes, sem atrasar a requisição que os gerou.
processador_trechos = SimpleSpanProcessor(exportador_trechos)

# Cria um novo fornecedor de rastreadores que é responsável por gerenciar
# os recursos necessários para criar e exportar trechos
fornecedor_rastreadores = TracerProvider(resource=recurso)

# Todo trecho finalizado passa pelo processador, que o repassa ao exportador
fornecedor_rastreadores.add_span_processor(processador_trechos)

# registra o fornecedor de rastreadores criado como o global
trace.set_tracer_provider(fornecedor_rastreadores)

# poderia ser fornecedor_rastreadores.get_tracer mas vamos assim pois ele é global
rastreador = trace.get_tracer("pedidos")

# Inicia uma aplicação web. O FastAPI emite por conta própria trechos, métricas e logs
# para os fornecedores globais do OpenTelemetry; o parâmetro telemetry desliga os três,
# e a saída fica só com a telemetria que este arquivo cria.
app = FastAPI(telemetry={"tracing": False, "metrics": False, "logs": False})


def consultar_estoque(quantidade):
    with rastreador.start_as_current_span("consultar_estoque") as trecho:
        trecho.set_attribute("estoque.disponivel", ESTOQUE_DISPONIVEL)
        time.sleep(ATRASO_ESTOQUE_S)
        if quantidade > ESTOQUE_DISPONIVEL:
            # A exceção atravessa o bloco with. Na saída, start_as_current_span grava a exceção
            # como um evento chamado "exception" e marca o status do trecho como ERROR.
            # Os parâmetros record_exception e set_status_on_exception desligam esse comportamento.
            raise EstoqueInsuficiente(
                f"pedido de {quantidade}, disponível {ESTOQUE_DISPONIVEL}"
            )


def autorizar_cartao():
    # Este trecho é neto do trecho da rota: o pai dele é cobrar_pagamento,
    # que é o trecho ativo no momento da chamada.
    with rastreador.start_as_current_span("autorizar_cartao"):
        time.sleep(ATRASO_CARTAO_S)


def cobrar_pagamento(valor):
    # Os atributos também podem ser informados na criação do trecho
    with rastreador.start_as_current_span(
        "cobrar_pagamento", attributes={"pagamento.valor": valor}
    ) as trecho:
        autorizar_cartao()
        # Um evento marca um instante dentro do trecho: tem nome e horário, mas não tem duração.
        # Serve para momentos que não justificam um trecho próprio.
        trecho.add_event("pagamento.autorizado")
        time.sleep(ATRASO_RECIBO_S)
        trecho.add_event("recibo.emitido")


def enviar_confirmacao():
    with rastreador.start_as_current_span("enviar_confirmacao"):
        time.sleep(ATRASO_CONFIRMACAO_S)


# Registra a rota /pedido
@app.get("/pedido")
def processar_pedido(quantidade: int = 1):
    with rastreador.start_as_current_span(
        "processar_pedido", attributes={"pedido.quantidade": quantidade}
    ) as trecho:
        try:
            consultar_estoque(quantidade)
        except EstoqueInsuficiente as erro:
            # O status ERROR de consultar_estoque não sobe para o trecho pai. Como a exceção
            # é tratada aqui e não atravessa este bloco with, o trecho da rota terminaria
            # com status UNSET se o status não fosse definido manualmente.
            trecho.set_status(StatusCode.ERROR, "estoque insuficiente")
            return JSONResponse(
                status_code=409,
                content={"mensagem": f"Estoque insuficiente: {erro}"},
            )

        valor = quantidade * PRECO_UNITARIO
        cobrar_pagamento(valor)
        enviar_confirmacao()
        return {
            "mensagem": "Pedido confirmado",
            "quantidade": quantidade,
            "valor": valor,
        }


if __name__ == "__main__":
    # Inicia o servidor web na porta 8080 com logs desligados para facilitar vizualização dos trechos
    uvicorn.run(app, port=8080, log_config=None)
