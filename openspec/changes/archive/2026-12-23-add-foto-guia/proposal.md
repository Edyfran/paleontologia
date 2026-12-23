# Proposal

## Why

O visitante escolhe um guia pela lista de guias ou pela página de um roteiro, e hoje só vê o nome, a apresentação e o contato. O cadastro do guia deve ter a foto dele.

## What Changes

- O formulário "Meu perfil de guia" ganha a foto do guia, para enviar, trocar ou remover.
- A foto passa pela mesma aprovação do resto do perfil.
- A lista de guias e a página do roteiro mostram a foto aprovada.
- Os dois guias fictícios ganham uma foto desenhada, sem rosto.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `turismo`: foto do guia no cadastro e no site
- `dados-ficticios`: foto dos guias de exemplo

## Impact

Um campo novo em `contas.Perfil`, um modelo para o arquivo, uma migração e a pasta `media/guias/`. O perfil do artesão não muda: a foto dele continua no portfólio.

## Escolha do projeto, aberta a mudança

- A foto é opcional. Obrigatória, ela impediria o guia sem foto de corrigir até o telefone, e quem já está aprovado teria de enviar uma.
