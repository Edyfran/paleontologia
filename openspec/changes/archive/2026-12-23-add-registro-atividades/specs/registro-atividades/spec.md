# Spec Delta

## Purpose

Permite saber quem fez cada alteração no portal, em qualquer seção, e não somente nas aprovações.

## ADDED Requirements

### Requirement: Registro de quem fez o quê

O portal DEVE (MUST) registrar toda ação que cria, altera, exclui, publica, aprova ou recusa algo pelo painel, com a pessoa, a ação, o item e a data e hora.

Origem: decidido; os campos item, data e hora são implícitos

#### Scenario: Aprovação

- **WHEN** o administrador da seção de turismo aprova um roteiro
- **THEN** o log mostra quem aprovou, qual roteiro e quando

#### Scenario: Alteração fora das aprovações

- **WHEN** uma pessoa autorizada altera um número do infográfico
- **THEN** o log mostra quem alterou, qual número e quando

#### Scenario: Exclusão

- **WHEN** o administrador exclui um sítio do Dinotour
- **THEN** o log mostra quem excluiu, qual sítio e quando
- **AND** o registro continua no log depois da exclusão

### Requirement: Quem vê o log

O administrador do portal DEVE (MUST) ver o log inteiro, o administrador de seção DEVE (MUST) ver somente o da própria seção, e os outros papéis não DEVEM (MUST NOT) ver o log.

Origem: decidido; negar aos outros papéis é implícito

#### Scenario: Administrador do portal

- **WHEN** o administrador do portal abre o log
- **THEN** ele vê os registros de todas as seções

#### Scenario: Administrador de seção

- **WHEN** o administrador da seção de turismo abre o log
- **THEN** ele vê os registros do turismo
- **AND** não vê os de outra seção

#### Scenario: Artesão

- **WHEN** um artesão abre o endereço do log
- **THEN** o portal nega o acesso

### Requirement: Log sem edição

O portal não DEVE (MUST NOT) permitir editar nem apagar registros do log pelo painel, nem ao administrador do portal.

Origem: decidido

#### Scenario: Tentativa de apagar

- **WHEN** o administrador do portal tenta alterar ou apagar um registro pelo painel
- **THEN** o portal recusa e o registro continua igual

### Requirement: Guarda por um ano

O portal DEVE (MUST) guardar cada registro do log por um ano.

Origem: decidido

#### Scenario: Registro com menos de um ano

- **WHEN** um registro tem onze meses
- **THEN** ele continua no log
