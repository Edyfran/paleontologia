# visual-site Specification

## Purpose

Dá às páginas públicas o cabeçalho, o rodapé, a página inicial e a aparência do site em Astro, que serve de modelo, sem levar o visitante a páginas que não existem.

## Requirements

### Requirement: Cabeçalho das páginas públicas

Toda página pública DEVE (MUST) ter o mesmo cabeçalho, com a marca do projeto, que leva ao início, a escolha de idioma e o menu com Artesanato, Turismo, Dinotour, Modelos 3D e Ações.

Origem: decidido

#### Scenario: Menu em toda página

- **WHEN** um visitante abre qualquer página pública
- **THEN** o cabeçalho mostra "Bacia do Rio do Peixe" com link para `/` e o menu com as cinco seções

#### Scenario: Seção aberta

- **WHEN** um visitante está em uma página do turismo
- **THEN** o item "Turismo" do menu está marcado como o atual, e nenhum outro está

#### Scenario: Celular sem JavaScript

- **WHEN** um visitante abre o portal no celular com o JavaScript desligado
- **THEN** o botão "Menu" abre a lista com as cinco seções

#### Scenario: Botão "Menu" no computador

- **WHEN** um visitante abre o portal em uma janela de 640 px até menos de 1360 px de largura
- **THEN** a barra mostra a marca, a escolha de idioma e o botão "Menu", e a lista das seções fica dentro do botão

#### Scenario: Janela larga

- **WHEN** a janela tem 1360 px ou mais
- **THEN** as cinco seções aparecem abertas na barra, e o botão "Menu" some

#### Scenario: Celular estreito

- **WHEN** a janela tem menos de 640 px
- **THEN** a barra mostra a marca e o botão "Menu", e a escolha de idioma fica dentro do botão

### Requirement: Escolha de idioma

O cabeçalho DEVE (MUST) oferecer português, inglês e espanhol, com o idioma atual marcado, e não DEVE (MUST) dar a entender que o portal já está traduzido.

Origem: decidido

#### Scenario: Página em português

- **WHEN** um visitante abre qualquer página pública do portal
- **THEN** a escolha de idioma tem PT, que leva a `/`, EN, que leva a `/en/`, e ES, que leva a `/es/`, com PT marcado como o atual

#### Scenario: Idioma sem tradução

- **WHEN** um visitante escolhe inglês ou espanhol
- **THEN** a página diz, nesse idioma, que a versão ainda não está pronta e tem um link para a versão em português
- **AND** a escolha de idioma marca o idioma escolhido

### Requirement: Rodapé das páginas públicas

Toda página pública DEVE (MUST) ter um rodapé com o nome do projeto, os links das seções e as logos das seis instituições do catálogo de artesãos, na ordem dele.

Origem: decidido

#### Scenario: Rodapé em toda página

- **WHEN** um visitante abre qualquer página pública
- **THEN** o rodapé mostra o nome do projeto, os links das cinco seções e os nomes SECTIES-PB, UFPB, IF Sertão PB e UFCG

#### Scenario: Logos de realização e apoio

- **WHEN** um visitante chega ao fim de qualquer página pública
- **THEN** a parte "Realização e apoio" mostra, nesta ordem, as logos do Governo da Paraíba (Secretaria de Estado da Ciência, Tecnologia, Inovação e Ensino Superior), da FapesQ-PB, do Instituto Federal do Sertão Paraibano (Campus Sousa), da UFPB, da UEPB e da UFCG
- **AND** cada logo tem as cores originais, fica sobre fundo claro e tem o nome da instituição como texto alternativo

### Requirement: Só links que funcionam

O cabeçalho, o rodapé e a página inicial não DEVEM (MUST) levar a páginas que não existem no portal.

Origem: decidido

#### Scenario: Links internos

- **WHEN** alguém segue cada link interno da página inicial, inclusive os do cabeçalho e do rodapé
- **THEN** todos abrem com sucesso

### Requirement: Página inicial ilustrada

A página inicial DEVE (MUST) ter a abertura ilustrada do site em Astro e apresentar o turismo, o Dinotour, o artesanato, os modelos 3D, as áreas com ações e quem faz o projeto.

Origem: decidido

#### Scenario: Seções da página

- **WHEN** um visitante abre `/`
- **THEN** o título principal é "Pegadas na pedra, história no sertão"
- **AND** o conteúdo da página tem links para o turismo, o Dinotour, o artesanato, os modelos 3D e cada área com ações

#### Scenario: Ações não se misturam

- **WHEN** existem ações publicadas em duas áreas e um visitante abre `/`
- **THEN** a página mostra as áreas e nenhuma das ações

### Requirement: Título das páginas internas

As páginas públicas do turismo, dos modelos 3D e das ações DEVEM (MUST) abrir com uma faixa que tem o título e o caminho desde o início.

Origem: decidido

#### Scenario: Caminho da página

- **WHEN** um visitante abre a página de uma ação
- **THEN** o caminho mostra Início, Ações, a área e a ação, com link em todos menos no último
- **AND** a página tem um só título principal, com o nome da ação

#### Scenario: Página não encontrada

- **WHEN** um visitante abre um endereço que não existe
- **THEN** a resposta tem código 404 e a página tem o cabeçalho e o rodapé do portal

### Requirement: Desenhos decorativos

Os desenhos não DEVEM (MUST) atrapalhar quem usa leitor de tela nem quem pediu menos movimento.

Origem: implícito

#### Scenario: Leitor de tela

- **WHEN** alguém percorre a página inicial com um leitor de tela
- **THEN** nenhum desenho é anunciado, e as logos das instituições são anunciadas pelo nome

#### Scenario: Menos movimento

- **WHEN** o aparelho do visitante pede menos movimento
- **THEN** nenhuma animação da página roda, e as pegadas aparecem todas

### Requirement: Painel sem mudança

O painel DEVE (MUST) continuar com o cabeçalho próprio e sem o rodapé do site.

Origem: implícito

#### Scenario: Painel aberto

- **WHEN** um administrador abre o painel
- **THEN** a página tem o menu do painel e não tem o menu nem o rodapé do site

### Requirement: Cores, fontes e medidas

As páginas públicas DEVEM (MUST) usar as cores, as fontes e as medidas das tabelas do design de `padrao-visual`.

Origem: decidido

#### Scenario: Valores em uso

- **WHEN** alguém lê o CSS que o portal entrega
- **THEN** cada cor da tabela de cores existe com o valor dela, e as duas fontes vêm do próprio portal

#### Scenario: Contraste

- **WHEN** um texto aparece em folhelho ou texto-suave sobre osso, osso-claro ou arenito, em folhelho sobre ocre, em oxido sobre osso ou osso-claro, ou em osso ou ocre-claro sobre folhelho
- **THEN** o contraste é de pelo menos 4,5 para 1, com o texto-suave de cada fundo

### Requirement: Componentes

As páginas públicas do início, do turismo, dos modelos 3D, das ações e de endereço não encontrado DEVEM (MUST) usar os mesmos componentes, com a aparência descrita no design de `padrao-visual` e no desta capacidade.

Origem: decidido

#### Scenario: Aviso em toda página

- **WHEN** um visitante abre qualquer página pública
- **THEN** o texto da faixa de aviso aparece antes da barra do topo

#### Scenario: Cartão inteiro clicável

- **WHEN** um visitante abre uma lista com cartões do turismo, dos modelos 3D ou das ações
- **THEN** cada cartão de item tem um só link, no título

### Requirement: Conteúdo da página inicial

A página inicial DEVE (MUST) ter as partes descritas no `design.md`, na ordem dele.

Origem: decidido

#### Scenario: Ordem das partes

- **WHEN** um visitante abre `/`
- **THEN** os títulos aparecem nesta ordem: "Pegadas na pedra, história no sertão", "Ações do projeto", "Explore o Vale de outros jeitos", "Visite o Vale dos Dinossauros" e "Quem faz o projeto"

### Requirement: Telas internas

Cada tela pública do turismo, dos modelos 3D e das ações DEVE (MUST) seguir a composição descrita no design da área dela, abaixo da faixa de título.

Origem: decidido

#### Scenario: Título e introdução

- **WHEN** um visitante abre uma das listas da tabela de telas
- **THEN** a página tem o título e a introdução dela

#### Scenario: Cartão sem foto

- **WHEN** um item da lista não tem foto
- **THEN** o cartão mostra um desenho: caatinga para ponto turístico e reflorestamento, camadas de rocha para restaurante, pegadas para sítio, e quadro de escola para educação
- **AND** nos modelos 3D, pegadas e camadas de rocha se alternam

### Requirement: Desenhos do cenário

O portal DEVE (MUST) ter os desenhos descritos no `design.md`, calculados sempre com o mesmo resultado.

Origem: decidido

#### Scenario: Desenho repetível

- **WHEN** alguém gera os desenhos de novo
- **THEN** os arquivos ficam iguais aos que o portal usa

### Requirement: Movimento

Para quem não pediu menos movimento, a página inicial DEVE (MUST) ter os movimentos descritos no `design.md`, feitos só com CSS.

Origem: decidido

#### Scenario: Sem JavaScript

- **WHEN** um visitante abre `/` com o JavaScript desligado
- **THEN** a página não depende de nenhum script para mostrar o conteúdo ou os movimentos
