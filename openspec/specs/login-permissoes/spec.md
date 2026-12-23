# login-permissoes Specification

## Purpose

Define quem entra no painel do portal, o que cada papel pode fazer e o que precisa de aprovação antes de aparecer no site.

## Requirements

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

### Requirement: Início do painel

A tela inicial do painel DEVE (MUST) ter um botão para cada item do menu que a pessoa pode usar.

Origem: escolha do assistente, aberta a mudança

#### Scenario: Botões iguais ao menu

- **WHEN** uma pessoa abre o início do painel
- **THEN** ela vê os mesmos destinos do menu, e nenhum que não possa usar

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

Origem: decidido

#### Scenario: Edita o próprio portfólio

- **WHEN** o artesão altera a descrição de um portfólio seu
- **THEN** a alteração entra na fila de aprovação

#### Scenario: Tenta editar o de outro

- **WHEN** o artesão abre direto o endereço de edição do portfólio de outro artesão
- **THEN** o portal nega o acesso
- **AND** nada é alterado

### Requirement: Aprovação antes de publicar

Tudo o que um artesão ou um guia envia DEVE (MUST) ser aprovado antes de aparecer no site público.

Origem: decidido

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

### Requirement: Primeiro administrador do portal

O primeiro administrador do portal DEVE (MUST) ser criado por um comando no servidor, com a senha escolhida por quem o roda.

Origem: decidido (nenhuma senha padrão); escolha do projeto (o comando)

#### Scenario: Instalação nova

- **WHEN** alguém roda `createsuperuser` em um portal sem contas
- **THEN** essa conta entra no painel e administra o portal inteiro

### Requirement: Senha provisória

Quem é cadastrado DEVE (MUST) trocar a senha provisória antes de usar o painel, para que só a própria pessoa saiba a senha.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Primeira entrada

- **WHEN** a pessoa entra com a senha provisória
- **THEN** ela só consegue trocar a senha ou sair

#### Scenario: Poder para quem não trocou

- **WHEN** alguém tenta dar papel de administrador ou permissão avulsa a uma conta que ainda usa a senha provisória
- **THEN** o portal recusa e explica o motivo

### Requirement: Permissões avulsas e conta desativada

Somente o administrador do portal DEVE (MUST) poder dar permissões avulsas e desativar contas, e ninguém DEVE (MUST) desativar a si mesmo.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Conta desativada

- **WHEN** o administrador do portal desativa uma conta
- **THEN** a pessoa sai do painel e não entra mais
- **AND** reativar não traz de volta a sessão antiga

#### Scenario: Outra pessoa tenta

- **WHEN** um administrador de seção abre a tela de permissões
- **THEN** o portal nega o acesso

#### Scenario: Desativar a si mesmo

- **WHEN** o administrador do portal tenta desativar a própria conta
- **THEN** o portal recusa

### Requirement: Retirada de papel

Quem pode dar um papel DEVE (MUST) poder tirá-lo, e o que a pessoa enviou por esse papel e espera aprovação DEVE (MUST) ser recusado.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Papel tirado

- **WHEN** o administrador da seção tira o papel de um artesão que tem um envio pendente
- **THEN** o envio fica recusado
- **AND** a pessoa perde o acesso às telas daquele papel

### Requirement: Lista de pessoas

O administrador do portal DEVE (MUST) ver todas as pessoas, e o de seção DEVE (MUST) ver somente as da própria seção.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Administrador de seção

- **WHEN** o administrador do turismo abre a lista de pessoas
- **THEN** ele vê os guias
- **AND** não vê quem só tem papel em outra seção

### Requirement: Perfil do artesão e do guia

O artesão e o guia DEVEM (MUST) poder escrever o próprio perfil público, com nome e apresentação, que passa por aprovação.

Origem: decidido (dados próprios e aprovação); escolha do projeto (os limites e os campos)

#### Scenario: Versão no ar durante a espera

- **WHEN** o artesão envia uma mudança e já tem um perfil aprovado
- **THEN** o site continua com a versão aprovada até alguém decidir

#### Scenario: Envio novo

- **WHEN** a pessoa envia de novo antes da decisão
- **THEN** só o envio mais novo espera aprovação

#### Scenario: Envio já decidido

- **WHEN** alguém tenta decidir de novo um envio aprovado ou recusado
- **THEN** nada muda
