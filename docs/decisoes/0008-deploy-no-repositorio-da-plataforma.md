# 0008 - Deploy no repositório da plataforma (GitOps)

- **Status:** Aceita
- **Data:** 2026-11-28
- **Substitui:** a parte de `deploy/` da [0002](0002-estrutura-de-pastas.md)

## Contexto

A [0002](0002-estrutura-de-pastas.md) previa que a infraestrutura das fases
seguintes (Ansible, manifestos do Kubernetes, observabilidade, Argo CD, DNS)
ficaria na pasta `deploy/` deste repositório, com o deploy numa VPS.

Na prática, o deploy foi feito numa plataforma Kubernetes efêmera na AWS, que
já existia como outro projeto
([gitops-pipeline](https://github.com/Halina23/gitops-pipeline-com-gate-de-qualidade)):
OpenTofu, Ansible, k3s e Argo CD, que depois recebeu também a observabilidade,
o HTTPS e os segredos (OpenBao). A VPS não foi contratada.

## Decisão

Separar **aplicação** e **plataforma** em dois repositórios:

- **Este repositório (aplicação):** código, testes, Dockerfile e CI. O CI testa,
  verifica vulnerabilidades e publica a imagem no GHCR com a tag `sha-<commit>`.
- **Repositório da plataforma:** infraestrutura e manifestos. Ele decide qual
  imagem roda (uma linha no `kustomization.yaml` do encurtador), e o Argo CD
  sincroniza o cluster com o Git.

A pasta `deploy/` sai deste repositório.

## Consequências

- Cada repositório tem uma responsabilidade: mudar o código não exige mexer na
  infraestrutura, e vice-versa. É o modelo comum de GitOps (repositório de
  aplicação + repositório de configuração).
- Colocar uma versão no ar passa a ser um PR no repositório da plataforma, com
  histórico e revisão, e não um comando manual.
- A configuração continua vindo de variáveis de ambiente (12-Factor App), então
  a mesma imagem roda no Docker Compose e no Kubernetes.
- Quem lê este repositório precisa do link para a plataforma para ver o deploy;
  o README aponta para ela.
