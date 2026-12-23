# Spec Delta

## Purpose

Publica o que cada área do projeto fez, com fotos e relato, protegendo o rosto das pessoas fotografadas.

## ADDED Requirements

### Requirement: Ações separadas por área

Cada área DEVE (MUST) mostrar somente as próprias ações, e o portal não DEVE (MUST) ter uma página que misture todas.

Origem: decidido

#### Scenario: Página da área

- **WHEN** existem ações de reflorestamento e de educação e o visitante abre o reflorestamento
- **THEN** ele vê somente as de reflorestamento

### Requirement: Conteúdo da ação

A ação DEVE (MUST) aceitar fotos, relato do que foi feito e local.

Origem: decidido

#### Scenario: Ação publicada

- **WHEN** o administrador da seção publica uma ação com duas fotos, relato e local
- **THEN** a página da ação mostra as duas fotos, o relato e o local

### Requirement: Infográfico do reflorestamento

A página do reflorestamento DEVE (MUST) mostrar o infográfico em cima e as ações embaixo.

Origem: decidido

#### Scenario: Ordem na página

- **WHEN** o visitante abre a página do reflorestamento
- **THEN** o infográfico aparece antes das ações

### Requirement: Detecção de rostos

O portal DEVE (MUST) procurar rostos em cada foto enviada para uma ação e, se achar, abrir a tela de borrar.

Origem: decidido

#### Scenario: Rosto encontrado

- **WHEN** o administrador da seção envia uma foto com um rosto de frente
- **THEN** a tela de borrar abre com o rosto marcado para escolha

### Requirement: Confirmação em cada foto

Uma foto de ação só DEVE (MUST) ir ao ar depois que quem publica confirmar, nela, que nenhum rosto de criança aparece.

Origem: decidido

#### Scenario: Sem confirmação

- **WHEN** a pessoa envia a tela de borrar sem marcar a confirmação
- **THEN** a foto continua fora do site

#### Scenario: Rosto de adulto sem borrão

- **WHEN** a detecção acha um rosto, a pessoa o desmarca e confirma que não há rosto de criança
- **THEN** a foto pode ir ao ar sem borrão nele
- **AND** o registro guarda quem confirmou

### Requirement: Pincel para borrar à mão

A tela de borrar DEVE (MUST) ter um pincel para cobrir rostos que a detecção não achou.

Origem: decidido

#### Scenario: Rosto de perfil

- **WHEN** a tela está aberta e a pessoa passa o pincel sobre um rosto de perfil não detectado
- **THEN** a foto publicada mostra essa região borrada

### Requirement: Original apagada

O portal DEVE (MUST) guardar somente a foto borrada e apagar a original.

Origem: decidido

#### Scenario: Depois de borrar

- **WHEN** a pessoa confirma o borrão
- **THEN** a foto original não existe mais no servidor
- **AND** o borrão faz parte do arquivo e não pode ser removido
