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
