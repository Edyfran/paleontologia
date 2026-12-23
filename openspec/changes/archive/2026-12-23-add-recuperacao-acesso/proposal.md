# Proposal

## Why

Quem esquece a senha hoje depende de um comando no servidor. E nada impede alguém de tentar senhas sem parar na tela de entrada.

## What Changes

- Quem administra redefine a senha de outra pessoa pelo painel.
- A entrada é bloqueada por 15 minutos depois de várias senhas erradas.

## Capabilities

### New Capabilities

- `recuperacao-acesso`: senha redefinida pelo painel e bloqueio de tentativas erradas

### Modified Capabilities

Nenhuma.

## Impact

Depende de `add-login-permissoes` e `add-registro-atividades`.

## Pendente

Nada impede o começo. Os números do bloqueio (5 erros, 15 minutos) e o limite do administrador de seção são escolha de projeto e podem mudar.

## Sugestões sem resposta

- Recuperação de senha por e-mail e saída automática por inatividade.
- Registrar no log as entradas e as tentativas recusadas.
