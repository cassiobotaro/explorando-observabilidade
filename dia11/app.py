import logging
from random import randint

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from opentelemetry import logs
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import (
    ConsoleLogRecordExporter,
    SimpleLogRecordProcessor,
)
from opentelemetry.sdk.resources import SERVICE_NAME, Resource

# Um dado de 1 lado não tem o que sortear
MINIMO_LADOS = 2


class DadoInvalido(Exception):
    pass


# O recurso descreve quem produz a telemetria, e o SDK o anexa a todos os registros de log
recurso = Resource.create({SERVICE_NAME: "lançador-de-dados"})

# Cria um novo exportador de registros de log para stdout (console, no nosso caso)
exportador_logs = ConsoleLogRecordExporter()

# SimpleLogRecordProcessor entrega cada registro ao exportador no instante em que o log é emitido,
# por isso o registro aparece na console durante a requisição.
# Fora de uma demonstração, o BatchLogRecordProcessor é o mais indicado: ele acumula os registros
# e os exporta em lotes, sem atrasar a requisição que os gerou.
processador_logs = SimpleLogRecordProcessor(exportador_logs)

# Cria um novo fornecedor de registradores (loggers) que é responsável por gerenciar
# os recursos necessários para criar e exportar registros de log
fornecedor_registradores = LoggerProvider(resource=recurso)

# Todo registro emitido passa pelo processador, que o repassa ao exportador
fornecedor_registradores.add_log_record_processor(processador_logs)

# registra o fornecedor de registradores criado como o global
logs.set_logger_provider(fornecedor_registradores)

# A ponte é um handler do módulo logging: recebe cada registro do logging, converte o registro
# para o modelo de log do OpenTelemetry e o entrega ao fornecedor de registradores.
# Sem o argumento logger_provider, a ponte usa o fornecedor global.
ponte = LoggingHandler()

# A aplicação escreve logs com o módulo logging da biblioteca padrão.
# Nas métricas e nos rastros o código chama a API do OpenTelemetry; nos logs, não:
# a API de logs do OpenTelemetry existe para quem escreve pontes como a que foi criada acima.
registrador = logging.getLogger("lançardado")

# Sem um nível próprio, o registrador herda o nível WARNING do registrador raiz
# e descarta os logs DEBUG e INFO antes de eles chegarem à ponte.
registrador.setLevel(logging.DEBUG)

# A ponte fica só no registrador da aplicação. No registrador raiz, a ponte também
# exportaria os logs das bibliotecas, como os do uvicorn.
registrador.addHandler(ponte)

# Inicia uma aplicação web. O FastAPI emite por conta própria trechos, métricas e logs
# para os fornecedores globais do OpenTelemetry; o parâmetro telemetry desliga os três,
# e a saída fica só com a telemetria que este arquivo cria.
app = FastAPI(telemetry={"tracing": False, "metrics": False, "logs": False})


def rolar_dado(lados):
    if lados < MINIMO_LADOS:
        raise DadoInvalido(
            f"o dado precisa de pelo menos {MINIMO_LADOS} lados, recebeu {lados}"
        )
    rolagem = randint(1, lados)
    # As chaves do parâmetro extra viram atributos do registro de log.
    # O valor da rolagem vai em um atributo, e não no texto, para que uma consulta
    # o encontre pelo nome sem precisar interpretar a mensagem.
    registrador.info("dado lançado", extra={"dado.lados": lados, "dado.valor": rolagem})
    return rolagem


# Registra a rota /lançar_dado
@app.get("/lançar_dado")
def lançar_dado(lados: int = 6):
    registrador.debug("requisição recebida", extra={"dado.lados": lados})
    try:
        return rolar_dado(lados)
    except DadoInvalido as erro:
        # exception emite um log de nível ERROR e anexa a exceção que está sendo tratada.
        # A ponte grava a exceção nos atributos exception.type, exception.message
        # e exception.stacktrace.
        registrador.exception("dado inválido", extra={"dado.lados": lados})
        return JSONResponse(
            status_code=400,
            content={"mensagem": f"Dado inválido: {erro}"},
        )


if __name__ == "__main__":
    # Inicia o servidor web na porta 8080 com logs do uvicorn desligados para facilitar vizualização
    # dos registros de log da aplicação
    uvicorn.run(app, port=8080, log_config=None)
