# Proposal

## Why

O servidor definitivo ainda não foi liberado (issue 16), e o portal precisa ser visto e testado por outras pessoas antes disso. O Render tem um plano grátis que basta para testes.

## What Changes

- `render.yaml` na raiz: descreve ao Render um serviço grátis e um banco grátis.
- `docker/render.sh`: a subida do portal de teste. Apaga tudo, recria o banco e carrega os dados fictícios.
- O Django entrega os arquivos estáticos quando `PORTAL_RENDER=1`, porque no Render não há Nginx.
- Com a mesma variável, o Django limita o tamanho dos envios, manda os cookies só por HTTPS e pede para não ser listado em buscadores.
- Comando `recomecar_do_zero`, que só roda com `PORTAL_DESCARTAVEL=1`.

## Capabilities

### New Capabilities

- `portal-de-teste`: publicação descartável, com dados fictícios

### Modified Capabilities

Nenhuma.

## Impact

O `compose.yaml`, o Nginx e `docker/entrada.sh` não mudam. Entra uma dependência, o WhiteNoise, sem efeito no servidor definitivo.

## Sugestões sem resposta

- Senha fixa das contas de teste, sorteada uma vez pelo Render, no lugar de uma senha nova a cada subida. Muda o requisito "Contas de teste" de `dados-ficticios`.
