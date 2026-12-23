# Spec Delta

## Purpose

Reúne guias, locais visitáveis e roteiros, com a rota de cada local e o link opcional para o passeio em 360 graus.

## ADDED Requirements

### Requirement: Cadastro de locais

O portal DEVE (MUST) permitir cadastrar locais visitáveis, como pontos turísticos, restaurantes e sítios.

Origem: ligação

#### Scenario: Restaurante

- **WHEN** uma pessoa autorizada cadastra um restaurante com nome e coordenadas
- **THEN** ele aparece entre os locais públicos

### Requirement: Quem cadastra locais

Somente o administrador do portal e o da seção de turismo DEVEM (MUST) poder cadastrar, editar e excluir locais.

Origem: sugestão adotada em 2026-12-23, aberta a mudança

#### Scenario: Guia tenta cadastrar

- **WHEN** um guia tenta cadastrar um local
- **THEN** o portal recusa e nada é gravado

#### Scenario: Local em uso

- **WHEN** um administrador tenta excluir um local que faz parte de um roteiro
- **THEN** o portal recusa e explica o motivo

### Requirement: Coordenadas públicas com rota

Todo local publicado DEVE (MUST) mostrar as coordenadas e um botão que abre a rota no Google Maps, salvo quando a opção de ocultar estiver ligada.

Origem: decidido

#### Scenario: Abrir rota

- **WHEN** o visitante clica no botão de rota de um sítio
- **THEN** o Google Maps abre com o destino nas coordenadas do sítio

### Requirement: Link opcional para o Dinotour

O local do tipo sítio DEVE (MUST) aceitar um link opcional para o sítio correspondente no Dinotour, que é um cadastro separado. Os outros tipos de local não têm esse link.

Origem: decidido

#### Scenario: Com link

- **WHEN** um local está ligado a um sítio do Dinotour
- **THEN** a página do local mostra o acesso ao passeio 360

#### Scenario: Sem link

- **WHEN** um local não tem sítio ligado
- **THEN** a página do local abre normalmente, sem o acesso ao 360

#### Scenario: Local que não é sítio

- **WHEN** alguém tenta ligar um restaurante ou ponto turístico a um sítio do Dinotour
- **THEN** o portal recusa e explica que só o tipo sítio aceita o link

### Requirement: Roteiros

O roteiro DEVE (MUST) ser uma sequência ordenada de locais, com quilometragem e o que fazer em cada ponto.

Origem: ligação

#### Scenario: Ordem dos pontos

- **WHEN** um guia cria um roteiro com três locais e ele é aprovado
- **THEN** a página mostra os três na ordem definida, com a quilometragem e o que fazer em cada um

### Requirement: Quilometragem digitada

Quem cria o roteiro DEVE (MUST) digitar a quilometragem de cada ponto, contada por estrada desde o ponto anterior.

Origem: sugestão adotada em 2026-12-23, aberta a mudança

#### Scenario: Total do roteiro

- **WHEN** um roteiro aprovado tem 12,5 km até o segundo ponto e 7,5 km até o terceiro
- **THEN** a página mostra as duas distâncias e o total de 20 km

### Requirement: Lista de guias

O portal DEVE (MUST) mostrar os guias com perfil aprovado e os roteiros que cada um faz.

Origem: ligação

#### Scenario: Guia com perfil aprovado

- **WHEN** o visitante abre a lista de guias
- **THEN** ele vê o nome público, a apresentação e os roteiros de cada guia com perfil aprovado

#### Scenario: Guia sem perfil aprovado

- **WHEN** um guia ainda não tem o perfil aprovado
- **THEN** ele não aparece no site

### Requirement: Roteiro livre para qualquer guia

Qualquer guia DEVE (MUST) poder marcar que também faz um roteiro publicado, mesmo criado por outro.

Origem: ligação

#### Scenario: Outro guia adere

- **WHEN** um guia marca que faz o roteiro criado por outro
- **THEN** a página do roteiro lista os dois guias

### Requirement: Contato do guia

O portal DEVE (MUST) mostrar o telefone e as redes que o guia preencheu, depois de aprovados.

Origem: interpretação de 2026-12-23 da decisão sobre o artesão, aberta a mudança

#### Scenario: Falar com o guia

- **WHEN** o visitante abre a página de um roteiro feito por um guia com telefone aprovado
- **THEN** ele vê o telefone e as redes do guia

#### Scenario: Guia sem contato

- **WHEN** o guia não preencheu telefone nem redes
- **THEN** a página mostra só o nome dele

### Requirement: Opção de ocultar as coordenadas

Cada local DEVE (MUST) ter uma opção para ocultar as coordenadas, desligada por padrão.

Origem: decidido

#### Scenario: Cadastro novo

- **WHEN** uma pessoa autorizada cadastra um local sem mexer na opção
- **THEN** as coordenadas e o botão de rota aparecem para o público

#### Scenario: Coordenadas ocultas

- **WHEN** a opção de ocultar está ligada e um visitante abre a página
- **THEN** a página não mostra as coordenadas, o ponto no mapa nem o botão de rota
- **AND** as coordenadas não aparecem no código da página nem em outra resposta pública do portal
