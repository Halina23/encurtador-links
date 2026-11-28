"""Métricas no formato do Prometheus, servidas numa porta separada da aplicação.

A porta da aplicação (8000) é a que o Ingress publica na internet. As métricas
ficam num servidor HTTP à parte (METRICS_PORT, padrão 9000), que o Ingress não
conhece: só quem está dentro do cluster (o Prometheus) consegue ler. Assim o
/metrics não é escondido por uma regra; ele simplesmente não existe na porta pública.
"""

import logging
from wsgiref.simple_server import WSGIServer

from prometheus_client import Counter, Gauge, Histogram, start_http_server

logger = logging.getLogger(__name__)

# --- Método RED: Rate, Errors, Duration ---

HTTP_REQUESTS = Counter(
    "http_requests",  # o prometheus-client adiciona o sufixo _total
    "Total de requisições HTTP",
    ["method", "route", "status"],
)

HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "Duração das requisições HTTP em segundos",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "http_requests_in_progress",
    "Requisições HTTP sendo processadas agora",
)

# --- Métricas de negócio ---

LINKS_CREATED = Counter("links_created", "Total de links curtos criados")
REDIRECTS = Counter("redirects", "Total de redirecionamentos realizados")


def start_metrics_server(port: int) -> WSGIServer:
    """Sobe o servidor de métricas numa thread própria. Porta 0: o sistema escolhe uma livre."""
    server, _thread = start_http_server(port, addr="0.0.0.0")
    logger.info("métricas disponíveis", extra={"metrics_port": server.server_port})
    return server
