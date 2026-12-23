# Proposal

## Why

O visitante precisa achar os locais, saber chegar e encontrar um guia que faça o roteiro.

## What Changes

- Cadastro de guias, locais e roteiros.
- Coordenadas públicas e botão de rota.

## Capabilities

### New Capabilities

- `turismo`: guias, locais, roteiros e ligação com o Dinotour

### Modified Capabilities

Nenhuma.

## Impact

Depende de `add-login-permissoes`, onde está a aprovação dos roteiros. O link do local para o Dinotour só funciona depois de `add-dinotour`.

## Pendente

- Confirmar as coordenadas públicas. A regra RNF06 de `docs/planejamento-site.md` só permite mostrar coordenadas de geossítios abertos à visitação. Não publicar coordenadas antes dessa confirmação.
- Quilometragem digitada ou calculada?
- O guia também pode cadastrar locais, ou só os administradores?

## Sugestões sem resposta

- Calcular a quilometragem pelas coordenadas, em vez de digitar.
