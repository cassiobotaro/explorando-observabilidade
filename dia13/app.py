from random import randint

import structlog
import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from opentelemetry import logs, trace
from opentelemetry.instrumentation.structlog import StructlogProcessor
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import (
    ConsoleLogRecordExporter,
    SimpleLogRecordProcessor,
)
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from opentelemetry.trace import StatusCode
from structlog.contextvars import bound_contextvars

# Um dado de 1 lado não tem o que sortear
MINIMO_LADOS = 2


class DadoInvalido(Exception):
    pass


# Os dois fornecedores abaixo recebem o mesmo recurso, para que os trechos
# e os registros de log saiam com o mesmo service.name
recurso = Resource.create({SERVICE_NAME: "lançador-de-dados"})

# Rastros: cada trecho (span) finalizado segue do fornecedor de rastreadores
# para o processador, e do processador para o exportador, que o escreve na console
fornecedor_rastreadores = TracerProvider(resource=recurso)
fornecedor_rastreadores.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

# registra o fornecedor de rastreadores criado como o global
trace.set_tracer_provider(fornecedor_rastreadores)

# poderia ser fornecedor_rastreadores.get_tracer mas vamos assim pois ele é global
rastreador = trace.get_tracer("lançardado")

# Logs: cada registro emitido segue do fornecedor de registradores (loggers)
# para o processador, e do processador para o exportador, que o escreve na console
fornecedor_registradores = LoggerProvider(resource=recurso)
fornecedor_registradores.add_log_record_processor(
    SimpleLogRecordProcessor(ConsoleLogRecordExporter())
)

# registra o fornecedor de registradores criado como o global
logs.set_logger_provider(fornecedor_registradores)

# O structlog monta cada log como um dicionário: o texto fica na chave "event", e cada
# argumento nomeado da chamada vira outra chave. O dicionário passa pelos processadores
# na ordem da lista.
structlog.configure(
    processors=[
        # Copia para o dicionário as chaves que bound_contextvars vinculou à requisição
        structlog.contextvars.merge_contextvars,
        # Grava o instante do log na chave "timestamp". Sem essa chave, a ponte
        # deixa nulo o campo timestamp do registro de log.
        structlog.processors.TimeStamper(),
        # A ponte do structlog é um processador: converte o dicionário em um registro de log
        # do OpenTelemetry e o entrega ao fornecedor de registradores global. A chave "event"
        # vira o corpo do registro, e as chaves restantes viram atributos.
        # Uma aplicação que também imprime os logs põe o renderizador (ConsoleRenderer,
        # JSONRenderer) depois da ponte. Um renderizador antes da ponte entregaria a ela
        # um texto no lugar do dicionário, e a ponte falharia com AttributeError.
        StructlogProcessor(),
    ],
    # O registrador padrão do structlog imprime cada log na saída padrão, no meio dos
    # registros que o exportador escreve. O ReturnLogger não imprime nada, e a única
    # saída dos logs passa a ser a do exportador.
    logger_factory=structlog.ReturnLoggerFactory(),
)

registrador = structlog.get_logger()

# Inicia uma aplicação web. O FastAPI emite por conta própria trechos, métricas e logs
# para os fornecedores globais do OpenTelemetry; o parâmetro telemetry desliga os três,
# e a saída fica só com a telemetria que este arquivo cria.
app = FastAPI(telemetry={"tracing": False, "metrics": False, "logs": False})


def rolar_dado(lados):
    with rastreador.start_as_current_span("rolar_dado"):
        if lados < MINIMO_LADOS:
            # A exceção atravessa o bloco with, e o trecho rolar_dado termina com status ERROR
            raise DadoInvalido(
                f"o dado precisa de pelo menos {MINIMO_LADOS} lados, recebeu {lados}"
            )
        rolagem = randint(1, lados)
        # Esta chamada só informa dado_valor. O atributo dado_lados também sai neste log,
        # porque a rota o vinculou à requisição.
        # Um argumento nomeado em Python não pode ter ponto, por isso os atributos
        # se chamam dado_valor e dado_lados, e não dado.valor e dado.lados.
        registrador.info("dado lançado", dado_valor=rolagem)
        return rolagem


# Registra a rota /lançar_dado
@app.get("/lançar_dado")
def lançar_dado(lados: int = 6):
    # bound_contextvars vincula dado_lados a todos os logs emitidos dentro do bloco with,
    # inclusive os de rolar_dado, e desfaz o vínculo na saída do bloco.
    with (
        rastreador.start_as_current_span("lançar_dado") as trecho,
        bound_contextvars(dado_lados=lados),
    ):
        registrador.debug("requisição recebida")
        try:
            return rolar_dado(lados)
        except DadoInvalido as erro:
            # exception emite um log de nível ERROR e marca no dicionário que há uma exceção
            # sendo tratada. A ponte a grava nos atributos exception.type, exception.message
            # e exception.stacktrace.
            registrador.exception("dado inválido")
            trecho.set_status(StatusCode.ERROR, "dado inválido")
            return JSONResponse(
                status_code=400,
                content={"mensagem": f"Dado inválido: {erro}"},
            )


if __name__ == "__main__":
    # Inicia o servidor web na porta 8080 com logs do uvicorn desligados para facilitar vizualização
    # dos trechos e dos registros de log da aplicação
    uvicorn.run(app, port=8080, log_config=None)
