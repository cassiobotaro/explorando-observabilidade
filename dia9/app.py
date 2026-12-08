from random import randint

import uvicorn
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

# Cria um novo exportador de trechos (spans) para stdout (console, no nosso caso)
exportador_trechos = ConsoleSpanExporter()

# SimpleSpanProcessor entrega cada trecho ao exportador no instante em que o trecho termina,
# por isso o trecho aparece na console logo após a requisição.
# Fora de uma demonstração, o BatchSpanProcessor é o mais indicado: ele acumula os trechos
# e os exporta em lotes, sem atrasar a requisição que os gerou.
processador_trechos = SimpleSpanProcessor(exportador_trechos)

# Cria um novo fornecedor de rastreadores que é responsável por gerenciar
# os recursos necessários para criar e exportar trechos
fornecedor_rastreadores = TracerProvider()

# Todo trecho finalizado passa pelo processador, que o repassa ao exportador
fornecedor_rastreadores.add_span_processor(processador_trechos)

# registra o fornecedor de rastreadores criado como o global
trace.set_tracer_provider(fornecedor_rastreadores)

# poderia ser fornecedor_rastreadores.get_tracer mas vamos assim pois ele é global
rastreador = trace.get_tracer("lançardado")

# Inicia uma aplicação web. O FastAPI emite por conta própria trechos, métricas e logs
# para os fornecedores globais do OpenTelemetry; o parâmetro telemetry desliga os três,
# e a saída fica só com a telemetria que este arquivo cria.
app = FastAPI(telemetry={"tracing": False, "metrics": False, "logs": False})


def rolar_dado():
    # Quando este trecho inicia, o trecho da rota ainda está ativo. Por isso o novo trecho
    # nasce como filho: herda o trace_id do trecho da rota e guarda o span_id dele em parent_id.
    with rastreador.start_as_current_span("rolar_dado") as trecho:
        # A rolagem de dados é feita com um número aleatório entre 1 e 6
        rolagem = randint(1, 6)
        # O atributo "dado.valor" registra no trecho qual foi o valor rolado
        trecho.set_attribute("dado.valor", rolagem)
        return rolagem


# Registra a rota /lançar_dado
@app.get("/lançar_dado")
def lançar_dado():
    # Nenhum trecho está ativo quando a requisição chega, então este é o trecho raiz:
    # ele inicia um novo rastro (trace) e não tem pai.
    # O trecho termina ao sair do bloco with, e só então segue para o exportador.
    with rastreador.start_as_current_span("lançar_dado"):
        return rolar_dado()


if __name__ == "__main__":
    # Inicia o servidor web na porta 8080 com logs desligados para facilitar vizualização dos trechos
    uvicorn.run(app, port=8080, log_config=None)
