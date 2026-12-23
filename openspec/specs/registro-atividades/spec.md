# registro-atividades Specification

## Purpose

Permite saber quem fez cada alteração no portal, em qualquer seção, e não somente nas aprovações.

## Requirements

### Requirement: Registro de quem fez o quê

O portal DEVE (MUST) registrar toda ação que cria, altera, exclui, publica, aprova ou recusa algo pelo painel, com a pessoa, a ação, o item e a data e hora.

Origem: decidido; os campos item, data e hora são implícitos; dizer o número pelo rótulo é escolha do assistente, aberta a mudança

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

#### Scenario: Limpeza

- **WHEN** o comando de limpeza roda
- **THEN** ele apaga só os registros com mais de 366 dias e diz quantos foram

### Requirement: Ação e registro juntos

A ação e o registro dela DEVEM (MUST) ser gravados juntos, e o que não mudou nada não DEVE (MUST NOT) ser registrado.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Falha ao registrar

- **WHEN** o registro de uma ação falha
- **THEN** a ação também não é gravada

#### Scenario: Salvar sem mudar

- **WHEN** alguém salva um formulário sem mudar nada, ou o portal recusa a ação
- **THEN** nenhum registro é criado

### Requirement: Log sem senha nem conteúdo

O log não DEVE (MUST NOT) guardar senhas nem o texto do conteúdo, só os nomes dos campos que mudaram. No infográfico, o nome é o rótulo do número.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Troca de senha

- **WHEN** uma pessoa troca a senha
- **THEN** o registro diz que ela mudou a própria conta, sem nenhuma das senhas

#### Scenario: Envio de perfil

- **WHEN** um artesão envia uma apresentação nova
- **THEN** o registro cita o campo, sem o texto

### Requirement: Consulta do log

A tela do log DEVE (MUST) mostrar os registros mais novos primeiro, em páginas de 50, com a hora de Fortaleza.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Mais de 50 registros

- **WHEN** há 60 registros e alguém abre a tela
- **THEN** ela mostra os 50 mais novos e a ligação para os mais antigos
