# Proposal

## Why

As outras funcionalidades precisam de um projeto Django que rode igual no computador de quem desenvolve, nos testes e no servidor.

## What Changes

- Projeto Django com PostgreSQL e uma página inicial provisória com as cores do site atual.
- Docker Compose com três contêineres: banco, Django e Nginx.
- Testes e verificação de estilo no GitHub Actions a cada PR.

## Capabilities

### New Capabilities

- `base-portal`: projeto que roda, configuração por ambiente e verificação de saúde

### Modified Capabilities

Nenhuma.

## Impact

O site em Astro continua na raiz e não muda. Os arquivos do Django ficam ao lado dele.

## Pendente

- Domínio, HTTPS e publicação no servidor ficam para uma mudança própria, quando o servidor existir.
- Conteúdo definitivo da página inicial.
