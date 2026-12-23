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

### Requirement: Coordenadas públicas com rota

Todo local publicado DEVE (MUST) mostrar as coordenadas e um botão que abre a rota no Google Maps, salvo quando a opção de ocultar estiver ligada.

Origem: decidido

#### Scenario: Abrir rota

- **WHEN** o visitante clica no botão de rota de um sítio
- **THEN** o Google Maps abre com o destino nas coordenadas do sítio

### Requirement: Link opcional para o Dinotour

O local DEVE (MUST) aceitar um link opcional para o sítio correspondente no Dinotour, que é um cadastro separado.

Origem: ligação

#### Scenario: Com link

- **WHEN** um local está ligado a um sítio do Dinotour
- **THEN** a página do local mostra o acesso ao passeio 360

#### Scenario: Sem link

- **WHEN** um local não tem sítio ligado
- **THEN** a página do local abre normalmente, sem o acesso ao 360

### Requirement: Roteiros

O roteiro DEVE (MUST) ser uma sequência ordenada de locais, com quilometragem e o que fazer em cada ponto.

Origem: ligação

#### Scenario: Ordem dos pontos

- **WHEN** um guia cria um roteiro com três locais e ele é aprovado
- **THEN** a página mostra os três na ordem definida, com a quilometragem e o que fazer em cada um

### Requirement: Roteiro livre para qualquer guia

Qualquer guia DEVE (MUST) poder marcar que também faz um roteiro publicado, mesmo criado por outro.

Origem: ligação

#### Scenario: Outro guia adere

- **WHEN** um guia marca que faz o roteiro criado por outro
- **THEN** a página do roteiro lista os dois guias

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
