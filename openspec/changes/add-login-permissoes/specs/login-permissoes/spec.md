# Spec Delta

## Purpose

Define quem entra no painel do portal, o que cada papel pode fazer e o que precisa de aprovação antes de aparecer no site.

## ADDED Requirements

### Requirement: Entrada no painel

O portal DEVE (MUST) dar acesso ao painel somente a quem informar credenciais válidas.

Origem: implícito

#### Scenario: Credenciais corretas

- **WHEN** uma pessoa cadastrada informa usuário e senha corretos
- **THEN** ela entra no painel
- **AND** vê somente as partes do painel que o seu papel permite

#### Scenario: Senha errada

- **WHEN** uma pessoa informa senha errada
- **THEN** o portal nega a entrada e mostra uma mensagem de erro

#### Scenario: Painel sem login

- **WHEN** um visitante abre o endereço de uma página do painel sem ter entrado
- **THEN** o portal pede login e não mostra o conteúdo

### Requirement: Cadastro de artesão e guia pelo administrador

Somente o administrador do portal e o administrador da seção correspondente DEVE (MUST) poder criar o cadastro e o login de um artesão ou de um guia.

Origem: decidido; o limite à própria seção é implícito

#### Scenario: Administrador cadastra

- **WHEN** o administrador do portal ou o da seção correspondente cria um artesão ou um guia
- **THEN** a pessoa cadastrada consegue entrar com o login criado

#### Scenario: Outro papel tenta cadastrar

- **WHEN** um artesão ou guia envia um cadastro de artesão ou de guia
- **THEN** o portal recusa e nenhum cadastro é criado

### Requirement: Artesão e guia com um login só

A mesma pessoa DEVE (MUST) poder ser artesão e guia com um único login.

Origem: decidido

#### Scenario: Dois papéis

- **WHEN** o administrador dá o papel de guia a uma pessoa que já é artesão
- **THEN** ela entra com o mesmo login
- **AND** consegue editar os seus portfólios e criar roteiros

### Requirement: Artesão edita só o que é dele

O artesão DEVE (MUST) poder editar os próprios dados e portfólios, e nenhum de outra pessoa.

Origem: ligação

#### Scenario: Edita o próprio portfólio

- **WHEN** o artesão altera a descrição de um portfólio seu
- **THEN** a alteração entra na fila de aprovação

#### Scenario: Tenta editar o de outro

- **WHEN** o artesão abre direto o endereço de edição do portfólio de outro artesão
- **THEN** o portal nega o acesso
- **AND** nada é alterado

### Requirement: Aprovação antes de publicar

Tudo o que um artesão ou um guia envia DEVE (MUST) ser aprovado antes de aparecer no site público.

Origem: decidido para roteiros de guia; ligação para artesãos

#### Scenario: Envio à espera

- **WHEN** um guia cria um roteiro ou um artesão edita um portfólio
- **THEN** o conteúdo novo fica marcado como pendente
- **AND** um visitante não vê o conteúdo novo

#### Scenario: Aprovado

- **WHEN** quem tem permissão de aprovar aceita o envio
- **THEN** o conteúdo novo aparece no site público

#### Scenario: Recusado

- **WHEN** quem tem permissão de aprovar recusa o envio
- **THEN** o conteúdo novo não aparece no site público

#### Scenario: Autor tenta aprovar

- **WHEN** um artesão ou guia sem permissão de aprovar tenta aprovar o próprio envio
- **THEN** o portal recusa
- **AND** o envio continua pendente

### Requirement: Quem aprova

Somente o administrador do portal e o administrador da seção correspondente DEVE (MUST) poder aprovar ou recusar um envio.

Origem: decidido

#### Scenario: Administrador do portal aprova

- **WHEN** o administrador do portal aprova um roteiro pendente
- **THEN** o portal aceita a aprovação

#### Scenario: Administrador da seção aprova

- **WHEN** o administrador da seção de turismo aprova um roteiro pendente
- **THEN** o portal aceita a aprovação

#### Scenario: Administrador de outra seção

- **WHEN** o administrador da seção de reflorestamento tenta aprovar um roteiro
- **THEN** o portal recusa
- **AND** o roteiro continua pendente

### Requirement: Administrador do portal controla tudo

O administrador do portal DEVE (MUST) poder fazer, em qualquer seção, tudo o que o administrador daquela seção pode.

Origem: decidido

#### Scenario: Publica em qualquer seção

- **WHEN** o administrador do portal publica uma ação na seção de reflorestamento e outra na de educação
- **THEN** o portal aceita as duas

### Requirement: Administrador de seção publica direto

O administrador de uma seção DEVE (MUST) poder publicar ações da própria seção sem aprovação.

Origem: decidido; o limite à própria seção é implícito

#### Scenario: Publica na própria seção

- **WHEN** o administrador da seção de reflorestamento publica uma ação de reflorestamento
- **THEN** a ação aparece no site na hora

#### Scenario: Tenta publicar em outra seção

- **WHEN** o administrador da seção de reflorestamento envia uma ação de educação
- **THEN** o portal recusa e nada é publicado

### Requirement: Permissão dos números do infográfico

Somente o administrador do portal e quem tem a permissão específica DEVE (MUST) poder alterar os números do infográfico.

Origem: decidido

#### Scenario: Com permissão

- **WHEN** uma pessoa com a permissão altera um número
- **THEN** o infográfico público mostra o número novo

#### Scenario: Sem permissão

- **WHEN** um administrador de seção sem a permissão tenta alterar um número
- **THEN** o portal recusa
- **AND** o número continua o mesmo

### Requirement: Administração do Dinotour

O administrador do portal e o administrador da seção do Dinotour DEVE (MUST) administrar o Dinotour com o mesmo login do portal.

Origem: decidido

#### Scenario: Mesmo login

- **WHEN** o administrador do portal ou o da seção do Dinotour já entrou no portal e abre a administração do Dinotour
- **THEN** ele acessa sem um segundo login

#### Scenario: Outro papel

- **WHEN** um artesão ou guia abre a administração do Dinotour
- **THEN** o portal nega o acesso

### Requirement: Permissão para a biblioteca 3D

Somente o administrador do portal, o administrador da seção e quem receber a permissão DEVE (MUST) poder cadastrar modelos 3D.

Origem: decidido

#### Scenario: Pessoa autorizada

- **WHEN** uma pessoa cadastrada com a permissão da biblioteca 3D envia um modelo
- **THEN** o modelo é cadastrado

#### Scenario: Pessoa sem permissão

- **WHEN** um artesão sem a permissão tenta enviar um modelo
- **THEN** o portal recusa e nenhum modelo é criado
