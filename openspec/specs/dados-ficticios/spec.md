# dados-ficticios Specification

## Purpose

Preenche um portal de teste com dados inventados em todas as áreas e os tira depois, sem tocar no que é de verdade.

## Requirements

### Requirement: Dados fictícios em todas as áreas

O portal DEVE (MUST) ter um comando que cria, já publicados, dados fictícios de artesãos, guias, locais, roteiros, ações, modelos 3D e sítios do Dinotour.

Origem: decidido (um comando para povoar com dados fictícios); escolha do assistente (o que entra em cada área)

#### Scenario: Portal vazio

- **WHEN** alguém roda o comando em um portal de teste vazio
- **THEN** cada área pública mostra conteúdo de exemplo, com imagens e modelos 3D gerados pelo próprio comando

#### Scenario: Rodar de novo

- **WHEN** alguém roda o comando outra vez
- **THEN** nada é duplicado
- **AND** só o que faltava é criado

#### Scenario: Falha no meio

- **WHEN** o comando falha antes do fim
- **THEN** nada fica gravado, nem no banco nem no disco

### Requirement: Nada de verdade nos exemplos

Os dados fictícios NÃO DEVE (MUST NOT) trazer nome, contato, foto ou localização de pessoa ou lugar de verdade, e DEVE (MUST) deixar claro que são exemplos.

Origem: decidido (todos falsos)

#### Scenario: Reconhecer um exemplo

- **WHEN** um visitante abre qualquer página criada pelo comando
- **THEN** o nome do conteúdo traz a palavra "Exemplo"
- **AND** os contatos usam números e endereços que não são de ninguém

### Requirement: Contas de teste

O comando DEVE (MUST) criar uma conta de teste para cada papel e mostrar a senha delas uma única vez. A senha NÃO DEVE (MUST NOT) estar no repositório nem ser previsível.

Origem: escolha do coordenador do projeto (uma conta por papel); decidido (nenhuma senha padrão)

#### Scenario: Entrar com cada papel

- **WHEN** alguém roda o comando e usa a senha mostrada
- **THEN** entra com qualquer das contas de teste e vê só o que aquele papel permite

#### Scenario: Senha perdida

- **WHEN** alguém roda o comando de novo
- **THEN** as contas de teste recebem outra senha sorteada, e a anterior deixa de valer

#### Scenario: Conta de alguém com o mesmo nome

- **WHEN** já existe uma conta de verdade com o nome de uma conta de teste
- **THEN** o comando avisa e não mexe nela

### Requirement: Apagar os exemplos

O portal DEVE (MUST) ter um comando que apaga todos os dados fictícios e as contas de teste, sem mudar o que é de verdade.

Origem: escolha do coordenador do projeto

#### Scenario: Portal só com exemplos

- **WHEN** alguém carrega os exemplos e depois os apaga
- **THEN** não sobra nada deles, no banco nem no disco, além das categorias do catálogo

#### Scenario: Conteúdo de verdade

- **WHEN** há conteúdo de verdade em cada área e alguém apaga os exemplos
- **THEN** ele continua como estava

#### Scenario: Exemplo usado por conteúdo de verdade

- **WHEN** um roteiro de verdade passa por um local de exemplo e alguém apaga os exemplos
- **THEN** o local fica, e o comando diz qual ficou e por quê

#### Scenario: Conta que já fez algo

- **WHEN** alguém usou uma conta de teste para mudar algo e depois apaga os exemplos
- **THEN** o registro de atividades continua inteiro
- **AND** a conta fica sem papel, sem senha e desativada
- **AND** carregar os exemplos de novo a devolve, com papel e outra senha

#### Scenario: Conta desativada por uma pessoa

- **WHEN** uma pessoa desativou uma conta de teste pelo painel e alguém carrega os exemplos de novo
- **THEN** a conta continua desativada

#### Scenario: Conta de exemplo que ganhou senha

- **WHEN** um administrador redefine a senha de uma conta de exemplo e alguém apaga os exemplos
- **THEN** a conta é apagada ou perde o acesso, como as outras

#### Scenario: Pessoa cadastrada por uma conta de teste

- **WHEN** uma conta de teste cadastrou uma pessoa, ou mudou o acesso de alguém, e alguém apaga os exemplos
- **THEN** a pessoa fica como está
- **AND** o comando diz quem conferir

### Requirement: Fora de produção

O comando que cria os dados fictícios DEVE (MUST) recusar a execução em um portal que não foi marcado como de teste.

Origem: decidido (nenhuma senha padrão); escolha do coordenador do projeto (a marca)

#### Scenario: Portal de verdade

- **WHEN** alguém roda o comando sem a permissão na configuração
- **THEN** ele recusa e não grava nada

### Requirement: Foto dos guias de exemplo

Os guias fictícios DEVEM (MUST) ter foto, desenhada pelo próprio comando, sem rosto e com a palavra "EXEMPLO".

Origem: escolha do assistente

#### Scenario: Guias com foto

- **WHEN** alguém carrega os dados fictícios em um portal vazio
- **THEN** a lista de guias mostra a foto dos dois guias de exemplo

#### Scenario: Apagar os exemplos

- **WHEN** alguém apaga os dados fictícios
- **THEN** as fotos dos guias saem do banco e do disco
