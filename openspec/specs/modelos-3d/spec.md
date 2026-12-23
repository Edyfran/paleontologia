# modelos-3d Specification

## Purpose

Oferece modelos abertos de paleontologia que o visitante pode ver em 3D no navegador e baixar para imprimir.

## Requirements

### Requirement: Modelos cadastráveis

O portal DEVE (MUST) permitir cadastrar modelos 3D novos pelo painel.

Origem: decidido

#### Scenario: Modelo novo

- **WHEN** uma pessoa autorizada cadastra um modelo com arquivo STL
- **THEN** ele aparece na biblioteca pública

### Requirement: Visualização no navegador

O visitante DEVE (MUST) poder ver o modelo STL em 3D no navegador, sem instalar nada.

Origem: decidido

#### Scenario: Girar o modelo

- **WHEN** o visitante abre a página de um modelo
- **THEN** ele vê o modelo e consegue girá-lo

### Requirement: Download

O visitante DEVE (MUST) poder baixar o arquivo STL do modelo.

Origem: decidido

#### Scenario: Baixar

- **WHEN** o visitante clica em baixar
- **THEN** ele recebe o arquivo original cadastrado

### Requirement: Versão leve automática

O portal DEVE (MUST) gerar uma versão leve do modelo no envio e usá-la na visualização.

Origem: decidido

#### Scenario: Envio de STL

- **WHEN** uma pessoa autorizada envia um arquivo STL
- **THEN** o portal guarda o original e uma versão leve
- **AND** a visualização usa a versão leve e o download entrega o original

### Requirement: Autor e licença

Cada modelo DEVE (MUST) mostrar o autor e uma licença que permita redistribuir.

Origem: sugestão adotada em 2026-12-23, aberta a mudança

#### Scenario: Página do modelo

- **WHEN** o visitante abre a página de um modelo
- **THEN** ele vê o autor e a licença, com a ligação para o texto dela

### Requirement: Quem cadastra

Somente o administrador do portal, o administrador da seção e quem tem a permissão da biblioteca 3D DEVEM (MUST) poder cadastrar, alterar e excluir modelos.

Origem: decidido; alterar e excluir são implícitos

#### Scenario: Pessoa com a permissão

- **WHEN** uma pessoa com a permissão da biblioteca 3D cadastra um modelo
- **THEN** ele é publicado

#### Scenario: Pessoa sem a permissão

- **WHEN** um artesão tenta cadastrar, alterar ou excluir um modelo
- **THEN** o portal recusa

#### Scenario: Exclusão

- **WHEN** uma pessoa autorizada exclui um modelo
- **THEN** ele some da biblioteca e os arquivos dele são apagados

### Requirement: Arquivo conferido

O portal DEVE (MUST) recusar arquivo que não seja um STL válido ou que passe do limite de tamanho, e explicar o motivo.

Origem: implícito

#### Scenario: Outro arquivo com nome de STL

- **WHEN** uma pessoa autorizada envia outro tipo de arquivo com nome terminado em `.stl`
- **THEN** o portal recusa e nada é guardado

### Requirement: Licenças que permitem redistribuir

O cadastro DEVE (MUST) aceitar somente CC0, CC BY, CC BY-SA, CC BY-NC e CC BY-NC-SA.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Outra licença

- **WHEN** alguém envia o cadastro sem licença ou com outra
- **THEN** o portal recusa e nada é publicado

### Requirement: Lista da biblioteca

A biblioteca DEVE (MUST) mostrar os modelos em ordem alfabética, 24 por página.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Mais de 24 modelos

- **WHEN** há 25 modelos e o visitante abre a biblioteca
- **THEN** ele vê 24 e a ligação para a página seguinte

### Requirement: Download sem o visualizador

O download DEVE (MUST) funcionar mesmo quando o navegador não consegue mostrar o modelo em 3D.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Sem JavaScript

- **WHEN** o visitante abre a página de um modelo com o JavaScript desligado
- **THEN** ele vê um aviso e o botão de baixar

### Requirement: Endereço que não muda

O endereço de um modelo DEVE (MUST) continuar o mesmo depois de publicado, mesmo que o nome mude.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Modelo renomeado

- **WHEN** alguém muda o nome de um modelo
- **THEN** a página dele continua no mesmo endereço
