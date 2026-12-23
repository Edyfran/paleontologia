# Proposal

## Why

Quem testa o portal encontra quase todas as telas vazias. Preencher tudo à mão, a cada banco novo, custa tempo e leva a usar dados de pessoas de verdade.

## What Changes

- `carregar_exemplos`, que já cria os dez artesãos do catálogo, passa a preencher todas as áreas.
- `apagar_exemplos` passa a tirar tudo o que o primeiro criou.
- Uma conta de teste para cada papel, com senha sorteada na hora.

## Capabilities

### New Capabilities

- `dados-ficticios`: dados inventados e contas de teste para um portal de teste

### Modified Capabilities

Nenhuma. O requisito "Artesãos de exemplo" de `add-catalogo-artesaos` continua valendo como está.

## Impact

Depende de todas as áreas já prontas. Os comandos se recusam a rodar sem `PORTAL_EXEMPLOS=1`.

## Escolhas de projeto, abertas a mudança

- Quantidades de cada área e a lista de contas de teste.
- Os sítios fictícios do Dinotour vêm sem vídeo: gerar um vídeo 360 pesaria no repositório ou no servidor.
