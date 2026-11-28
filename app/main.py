from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.database import engine
from app.observability.logging import setup_logging
from app.observability.metrics import start_metrics_server
from app.observability.middleware import observability_middleware
from app.observability.tracing import setup_tracing
from app.routes import health, links, web

setup_logging(settings.log_level)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Sobe o servidor de métricas com a aplicação e o desliga no encerramento."""
    metrics_server = start_metrics_server(settings.metrics_port)
    yield
    metrics_server.shutdown()
    metrics_server.server_close()


app = FastAPI(title="Encurtador de Links", version="0.1.0", lifespan=lifespan)
app.middleware("http")(observability_middleware)
# Depois do nosso middleware: o do OpenTelemetry fica por fora e o span já existe
# quando o log de acesso é escrito (assim ele sai com o trace_id).
setup_tracing(app, engine)

app.include_router(health.router)
app.include_router(web.router)
# Por último, porque contém a rota "pega-tudo" /{code}.
app.include_router(links.router)
