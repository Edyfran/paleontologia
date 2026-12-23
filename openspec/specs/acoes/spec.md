# acoes Specification

## Purpose

Publica o que cada área do projeto fez, com fotos e relato, protegendo o rosto das pessoas fotografadas.

## Requirements

### Requirement: Ações separadas por área

Cada área DEVE (MUST) mostrar somente as próprias ações, e o portal não DEVE (MUST) ter uma página que misture todas.

Origem: decidido

#### Scenario: Página da área

- **WHEN** existem ações de reflorestamento e de educação e o visitante abre o reflorestamento
- **THEN** ele vê somente as de reflorestamento

### Requirement: Conteúdo da ação

A ação DEVE (MUST) aceitar fotos, relato do que foi feito e local.

Origem: decidido

#### Scenario: Ação publicada

- **WHEN** o administrador da seção publica uma ação com duas fotos, relato e local
- **THEN** a página da ação mostra as duas fotos, o relato e o local

### Requirement: Infográfico do reflorestamento

A página do reflorestamento DEVE (MUST) mostrar o infográfico em cima e as ações embaixo.

Origem: decidido

#### Scenario: Ordem na página

- **WHEN** o visitante abre a página do reflorestamento
- **THEN** o infográfico aparece antes das ações

### Requirement: Detecção de rostos

O portal DEVE (MUST) procurar rostos em cada foto enviada para uma ação e abrir a tela de borrar em toda foto, com os rostos achados já marcados.

Origem: decidido (procurar e borrar); escolha do assistente, aberta a mudança (abrir também sem rosto achado, porque a confirmação é em cada foto)

#### Scenario: Rosto encontrado

- **WHEN** o administrador da seção envia uma foto com um rosto de frente
- **THEN** a tela de borrar abre com o rosto marcado para escolha

#### Scenario: Nenhum rosto encontrado

- **WHEN** a detecção não acha rosto em uma foto
- **THEN** a tela de borrar abre do mesmo jeito e avisa que a detecção pode falhar

### Requirement: Confirmação em cada foto

Uma foto de ação só DEVE (MUST) ir ao ar depois que quem publica confirmar, nela, que nenhum rosto de criança aparece.

Origem: decidido

#### Scenario: Sem confirmação

- **WHEN** a pessoa envia a tela de borrar sem marcar a confirmação
- **THEN** a foto continua fora do site

#### Scenario: Rosto de adulto sem borrão

- **WHEN** a detecção acha um rosto, a pessoa o desmarca e confirma que não há rosto de criança
- **THEN** a foto pode ir ao ar sem borrão nele
- **AND** o registro guarda quem confirmou

### Requirement: Pincel para borrar à mão

A tela de borrar DEVE (MUST) ter um pincel para cobrir rostos que a detecção não achou.

Origem: decidido

#### Scenario: Rosto de perfil

- **WHEN** a tela está aberta e a pessoa passa o pincel sobre um rosto de perfil não detectado
- **THEN** a foto publicada mostra essa região borrada

### Requirement: Original apagada

O portal DEVE (MUST) guardar somente a foto borrada e apagar a original.

Origem: decidido

#### Scenario: Depois de borrar

- **WHEN** a pessoa confirma o borrão
- **THEN** a foto original não existe mais no servidor
- **AND** o borrão faz parte do arquivo e não pode ser removido

### Requirement: Publicar e retirar

A ação DEVE (MUST) nascer fora do site e só aparecer quando for publicada, e quem publica DEVE (MUST) poder retirá-la sem apagar.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Retirada

- **WHEN** o administrador da seção retira uma ação do site
- **THEN** o visitante não a vê mais, nem as fotos dela
- **AND** ela continua no painel

#### Scenario: Foto por conferir

- **WHEN** alguém tenta publicar uma ação com uma foto ainda não confirmada
- **THEN** o portal recusa e explica o motivo

### Requirement: Foto sem borrão não vaza

Enquanto não for confirmada, a foto DEVE (MUST) ficar visível somente a quem pode publicar na seção, e o portal DEVE (MUST) apagá-la depois de 24 horas.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Visitante tenta abrir

- **WHEN** um visitante abre o endereço de uma foto ainda não confirmada
- **THEN** o portal responde que ela não existe

#### Scenario: Foto esquecida

- **WHEN** passam 24 horas sem confirmação e a limpeza roda
- **THEN** a foto e o arquivo dela são apagados

### Requirement: Falha da detecção

Se a procura de rostos falhar, o portal DEVE (MUST) recusar a foto, e nunca seguir como se não houvesse rosto.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Detecção que não termina

- **WHEN** a procura de rostos falha ou passa do tempo
- **THEN** nenhuma foto do envio é guardada
- **AND** a tela pede para tentar de novo

### Requirement: Limites das fotos

A ação DEVE (MUST) aceitar até 20 fotos, enviadas de 3 em 3, cada uma com descrição obrigatória para quem não enxerga a imagem.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Envio acima do limite

- **WHEN** alguém envia quatro fotos de uma vez
- **THEN** o portal recusa todas e explica o limite

### Requirement: Números do infográfico

O infográfico DEVE (MUST) ter até 8 números, cada um com valor e rótulo, e não DEVE (MUST NOT) aparecer no site se estiver vazio.

Origem: decidido (números editáveis); escolha do projeto (a quantidade)

#### Scenario: Linha pela metade

- **WHEN** alguém preenche o valor sem o rótulo
- **THEN** o portal recusa e nada é gravado

#### Scenario: Nenhum número

- **WHEN** todos os números são apagados
- **THEN** a página do reflorestamento abre sem o infográfico
