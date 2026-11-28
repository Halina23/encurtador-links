# Encurtador de Links

[![CI](https://github.com/Halina23/encurtador-links/actions/workflows/ci.yml/badge.svg)](https://github.com/Halina23/encurtador-links/actions/workflows/ci.yml)

Um mini Bit.ly: você cola um link comprido e recebe um link curto. Cada acesso
ao link curto redireciona para o destino e registra o clique (data e hora).

Este é um projeto de estudo de **DevOps**. A aplicação é simples de propósito:
o foco está em como ela é empacotada, testada, observada e entregue. Ele evoluiu
em fases, do localhost até um cluster Kubernetes na AWS com GitOps.

**Em produção**, o encurtador roda na
[plataforma GitOps na AWS](https://github.com/Halina23/gitops-pipeline-com-gate-de-qualidade)
(outro repositório): k3s, Argo CD, HTTPS com Let's Encrypt, segredos no OpenBao e
observabilidade completa, com métricas, logs e traces no Grafana e alertas por e-mail.

## Destaques

- **Container enxuto e seguro:** imagem multi-stage, usuário não-root, base fixada
  por digest e scan de vulnerabilidades (Trivy) no CI.
- **Testes contra um PostgreSQL de verdade**, com as migrations aplicadas e
  desfeitas a cada rodada.
- **Observável desde o código:** logs JSON com `request_id` e `trace_id`,
  métricas RED e traces OpenTelemetry da requisição e de cada consulta ao banco.
- **Pronto para Kubernetes:** probes de liveness e readiness separadas, métricas
  numa porta própria (fora da internet) e links corretos atrás de proxy HTTPS.
- **Testado sob carga** com k6: sem falhas até 150 usuários simultâneos.

## Arquitetura

### Local (Docker Compose)

```
              ┌──────────────── Docker Compose ─────────────────┐
navegador ───►│  app (FastAPI)  ──►  db (PostgreSQL 18)          │
 :8000        │      ▲                   ▲                       │
              │      │                   │  migrate (Alembic)    │
              │  /health, :9000/metrics  │  roda e termina       │
              └──────────────────────────────────────────────────┘
```

| Componente | Tecnologia |
|---|---|
| API e página web | Python 3.12, FastAPI, Jinja2 |
| Banco de dados | PostgreSQL 18, SQLAlchemy, Alembic (migrations) |
| Dependências | uv (`pyproject.toml` + `uv.lock`) |
| Containers | Docker (multi-stage, não-root) e Docker Compose |
| Observabilidade | Logs em JSON, métricas no formato Prometheus |
| Qualidade | pytest, Ruff, Hadolint, pre-commit |
| CI | GitHub Actions, Trivy, Dependabot, GHCR |

### Em produção (AWS)

```
navegador ─https─► Traefik ─► encurtador ─► PostgreSQL
                                 │  :9000/metrics ──► Prometheus ─► Grafana / Alertmanager
                                 │  logs (stdout)  ──► Alloy ─► Loki
                                 │  traces (OTLP)  ──► Alloy ─► Tempo
           senha do banco: OpenBao ─► External Secrets ─► Secret do Kubernetes
```

O CI deste repositório publica a imagem no GHCR; o repositório da plataforma
escolhe qual versão roda e o Argo CD aplica
([ADR 0008](docs/decisoes/0008-deploy-no-repositorio-da-plataforma.md)).

## Como rodar

**Pré-requisitos:** Docker com Docker Compose e `make`.

```bash
git clone https://github.com/Halina23/encurtador-links.git
cd encurtador-links
cp .env.example .env   # troque POSTGRES_PASSWORD (ex.: openssl rand -hex 16)
make up
```

Acesse **http://localhost:8000**.

O `make up` sobe os serviços na ordem certa: o banco fica saudável, as
migrations rodam e só então a aplicação inicia.

### Endpoints

| Rota | Descrição |
|---|---|
| `GET /` | Página com o formulário |
| `POST /api/links` | Cria um link curto: `{"url": "https://..."}` |
| `GET /api/links/{code}` | Dados do link e total de cliques |
| `GET /{code}` | Redireciona (307) e registra o clique |
| `GET /health` | Liveness: o processo está respondendo |
| `GET /ready` | Readiness: o banco está acessível |
| `GET /docs` | Documentação interativa da API |

As métricas (formato Prometheus) ficam numa **porta separada**:
`http://localhost:9000/metrics`. A porta da aplicação é a que fica pública na
internet; a de métricas só é acessível de dentro do cluster, pelo Prometheus.

### Configuração

Variáveis lidas do `.env` (modelo em [`.env.example`](.env.example)):

| Variável | Descrição | Padrão |
|---|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Credenciais do banco | obrigatórias |
| `BASE_URL` | Endereço usado para montar os links curtos. Vazio: usa o endereço da requisição | vazio (o `compose.yaml` define `http://localhost:8000`) |
| `LOG_LEVEL` | Nível dos logs | `INFO` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Para onde enviar os traces (OTLP/HTTP, ex.: `http://alloy:4318`). Vazio: traces desligados | vazio |
| `OTEL_SERVICE_NAME` | Nome do serviço nos traces | `encurtador` |
| `APP_PORT` | Porta da sua máquina onde a aplicação fica acessível | `8000` |
| `METRICS_PORT` | Porta do servidor de métricas (na sua máquina, no Compose; e dentro do container) | `9000` |

## Desenvolvimento

**Pré-requisitos adicionais:** [uv](https://docs.astral.sh/uv/).

```bash
uv sync                      # instala as dependências no .venv
uv run pre-commit install    # ativa as verificações antes de cada commit
make check                   # lint + hadolint + testes
```

Os testes rodam contra um PostgreSQL de verdade, num container descartável
(`encurtador-test-db`, dados em memória). O `make test` sobe esse container
sozinho quando necessário. A cada rodada, as migrations são aplicadas e
desfeitas, então elas também são testadas.

### Comandos

| Comando | O que faz |
|---|---|
| `make up` / `make down` | Sobe / derruba o ambiente (os dados ficam no volume) |
| `make logs` | Acompanha os logs da aplicação |
| `make ps` | Estado dos serviços |
| `make test` | Roda os testes |
| `make lint` / `make format` | Verifica / corrige o código com Ruff |
| `make hadolint` | Verifica o Dockerfile |
| `make check` | Tudo o que o CI roda |
| `make carga TIPO=load BASE_URL=http://...` | Teste de carga com k6 (`smoke`, `load` ou `stress`) |

### Teste de carga (k6)

O roteiro [`tests/carga/encurtador.js`](tests/carga/encurtador.js) simula o uso
típico: 80% abrindo links, 15% criando links e 5% acessando códigos inexistentes.

| Tipo | Usuários virtuais | Duração |
|---|---|---|
| `smoke` | 1 | 30 s |
| `load` | até 20 | 5 min |
| `stress` | até 150 | 8 min |

Critérios de aprovação: menos de 1% de falhas, p95 abaixo de 1 s e mais de 99%
dos checks corretos. Resultados do teste no ambiente da AWS (pod limitado a
0,5 núcleo de CPU): sem falhas até 150 usuários; a latência no servidor sobe a
partir de ~90 req/s e o pod satura em ~113 req/s. Detalhes no
[postmortem 006](https://github.com/Halina23/gitops-pipeline-com-gate-de-qualidade/blob/master/docs/incidentes/006-teste-de-carga-limite-de-cpu.md)
do repositório da plataforma.

## Observabilidade

- **Logs:** JSON no stdout, com `request_id` e `trace_id` em todos os logs de
  uma mesma requisição. As chamadas a `/health` e `/ready` não geram log.
- **Traces** (OpenTelemetry): cada requisição vira um trace, com um span para o
  HTTP e um span filho para cada consulta ao banco, enviados por OTLP. O
  `trace_id` nos logs liga um log ao trace dele (no Grafana: Loki → Tempo). Se o
  coletor estiver fora do ar, a aplicação segue normal e só registra um aviso.
- **Métricas** (método RED):
  - `http_requests_total{method, route, status}`
  - `http_request_duration_seconds{method, route}` (histograma)
  - `http_requests_in_progress`
  - `links_created_total` e `redirects_total`

As labels usam o modelo da rota (`/{code}`), nunca o valor, para não explodir
a cardinalidade.

## CI

A cada push, o [workflow](.github/workflows/ci.yml) roda:

1. **Lint:** `make lint` e `make hadolint`
2. **Testes:** pytest contra um PostgreSQL 18 (service container)
3. **Build + Trivy:** build da imagem e scan de vulnerabilidades; reprova se
   houver CRITICAL com correção disponível

Na `main`, a imagem é publicada no GitHub Container Registry com a tag
`sha-<commit>` (a que vai para produção) e `latest`:

```bash
docker pull ghcr.io/halina23/encurtador-links:latest
```

A `main` é protegida: o merge exige os três checks verdes. O Dependabot abre
PRs semanais para Python, Docker e GitHub Actions.

## Estrutura

```
app/                  aplicação (rotas, modelos, observabilidade, template)
migrations/           migrations do banco (Alembic)
tests/                testes (pytest)
docs/decisoes/        ADRs (registro de decisões)
.github/              CI, Dependabot e template de PR
```

## Decisões

As escolhas do projeto estão registradas como ADRs em
[`docs/decisoes/`](docs/decisoes/).

## Fases do projeto

- [x] **Fase 1:** aplicação no localhost com Docker Compose, testes,
  observabilidade básica e CI
- [x] **Fase 2:** deploy em Kubernetes (k3s) na AWS, criado com OpenTofu e
  Ansible e entregue por GitOps com Argo CD (no lugar da VPS prevista)
- [x] **Fase 3:** Prometheus, Grafana, Loki, Tempo (OpenTelemetry), alertas por
  e-mail e testes de carga com k6
- [x] **Fase 4:** HTTPS com cert-manager e Let's Encrypt, e segredos no OpenBao
  com External Secrets Operator

A infraestrutura de todas as fases, os incidentes documentados e as simulações de
falha estão no
[repositório da plataforma](https://github.com/Halina23/gitops-pipeline-com-gate-de-qualidade).
