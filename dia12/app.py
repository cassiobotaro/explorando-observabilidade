import logging
from random import randint

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from opentelemetry import logs, trace
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import (
    ConsoleLogRecordExporter,
    SimpleLogRecordProcessor,
)
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from opentelemetry.trace import StatusCode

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

# A ponte converte cada registro do módulo logging em um registro de log do OpenTelemetry.
# Nenhuma linha deste arquivo liga a ponte ao fornecedor de rastreadores: ao converter
# um registro, a ponte lê o contexto atual, e o SDK copia do trecho ativo nesse contexto
# o trace_id e o span_id do registro de log.
ponte = LoggingHandler()

registrador = logging.getLogger("lançardado")

# Sem um nível próprio, o registrador herda o nível WARNING do registrador raiz
# e descarta os logs DEBUG e INFO antes de eles chegarem à ponte.
registrador.setLevel(logging.DEBUG)
registrador.addHandler(ponte)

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
        # O trecho ativo é rolar_dado, então este log sai com o span_id de rolar_dado
        registrador.info(
            "dado lançado", extra={"dado.lados": lados, "dado.valor": rolagem}
        )
        return rolagem


# Registra a rota /lançar_dado
@app.get("/lançar_dado")
def lançar_dado(lados: int = 6):
    with rastreador.start_as_current_span("lançar_dado") as trecho:
        # O trecho ativo é lançar_dado, então este log sai com o span_id de lançar_dado
        registrador.debug("requisição recebida", extra={"dado.lados": lados})
        try:
            return rolar_dado(lados)
        except DadoInvalido as erro:
            # O trecho rolar_dado já terminou, e o trecho ativo voltou a ser lançar_dado.
            # O log do erro sai com o span_id de lançar_dado, e não com o do trecho que falhou.
            registrador.exception("dado inválido", extra={"dado.lados": lados})
            trecho.set_status(StatusCode.ERROR, "dado inválido")
            return JSONResponse(
                status_code=400,
                content={"mensagem": f"Dado inválido: {erro}"},
            )


if __name__ == "__main__":
    # Inicia o servidor web na porta 8080 com logs do uvicorn desligados para facilitar vizualização
    # dos trechos e dos registros de log da aplicação
    uvicorn.run(app, port=8080, log_config=None)
