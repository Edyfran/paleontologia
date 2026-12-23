# Proposal

## Why

Várias pessoas vão publicar, aprovar e excluir conteúdo. É preciso saber quem fez o quê.

## What Changes

- Registro automático das ações feitas no painel, em todas as seções.

## Capabilities

### New Capabilities

- `registro-atividades`: log de quem fez o quê no portal

### Modified Capabilities

Nenhuma.

## Impact

Entra logo depois de `add-login-permissoes`. Toda funcionalidade seguinte precisa registrar as suas ações, por isso adicionar o log no fim sairia mais caro.

## Pendente

- Quem pode ver o log.
- Por quanto tempo ele fica guardado.

## Sugestões sem resposta

- Ninguém edita nem apaga o log pelo painel.
- O administrador do portal vê tudo, e o da seção vê só o que é da seção dele.
- Registrar também entradas no painel e tentativas recusadas.
- Nunca gravar no log senha nem cópia de foto apagada, para não guardar o rosto que o borrão removeu.
