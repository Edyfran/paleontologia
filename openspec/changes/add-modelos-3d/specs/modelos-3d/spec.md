# Spec Delta

## Purpose

Oferece modelos abertos de paleontologia que o visitante pode ver em 3D no navegador e baixar para imprimir.

## ADDED Requirements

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
