# dinotour Specification

## Purpose

Mostra os sítios em vídeo e foto de 360 graus e permite que o administrador cadastre sítios e mídias novas pelo painel.

## Requirements

### Requirement: Sítios cadastráveis

Quem administra o Dinotour DEVE (MUST) poder criar, editar e excluir sítios pelo painel.

Origem: decidido

#### Scenario: Sítio novo

- **WHEN** o administrador cria um sítio com nome, descrição e coordenadas
- **THEN** ele aparece no Dinotour sem mudança no código

### Requirement: Várias mídias por sítio

Cada sítio DEVE (MUST) aceitar vários vídeos 360, várias fotos 360 e várias fotos normais.

Origem: decidido

#### Scenario: Mídias variadas

- **WHEN** o administrador envia dois vídeos 360, uma foto 360 e três fotos normais para um sítio
- **THEN** a página do sítio mostra as seis mídias

### Requirement: Vídeo somente 360

O portal DEVE (MUST) recusar vídeo sem metadata 360.

Origem: decidido

#### Scenario: Vídeo 360 válido

- **WHEN** o administrador envia um vídeo com metadata 360
- **THEN** o portal aceita o vídeo

#### Scenario: Vídeo sem metadata

- **WHEN** o administrador envia um vídeo sem metadata 360
- **THEN** o portal recusa e explica o motivo
- **AND** nenhum arquivo fica guardado

### Requirement: Foto normal ou 360

Quem envia uma foto DEVE (MUST) escolher entre normal e 360, e a foto 360 DEVE (MUST) ter metadata 360.

Origem: decidido

#### Scenario: Foto normal

- **WHEN** o administrador escolhe "normal" e envia uma foto comum
- **THEN** o portal aceita e mostra como foto comum

#### Scenario: 360 sem metadata

- **WHEN** o administrador escolhe "360" e envia uma foto sem metadata 360
- **THEN** o portal recusa e explica o motivo

### Requirement: Vídeo em 8K

O portal DEVE (MUST) aceitar e exibir vídeos 360 em 8K.

Origem: decidido

#### Scenario: Envio em 8K

- **WHEN** o administrador envia um vídeo 360 em 8K com metadata
- **THEN** o portal guarda o vídeo sem reduzir a resolução
- **AND** o visitante consegue assistir em 8K em um aparelho compatível

### Requirement: Versões menores do vídeo

Cada vídeo DEVE (MUST) aceitar também uma versão 4K e uma leve, opcionais. O player DEVE (MUST) abrir em uma versão adequada ao aparelho, e o 8K, quando houver outra versão, só por escolha de quem assiste.

Origem: decidido

#### Scenario: Com versões menores

- **WHEN** um vídeo tem as três versões e o visitante o abre
- **THEN** ele não começa em 8K
- **AND** o visitante pode escolher o 8K

#### Scenario: Só 8K

- **WHEN** um vídeo só tem a versão 8K
- **THEN** ele é publicado e abre em 8K
- **AND** um aparelho que não o toca mostra um aviso no lugar do vídeo

### Requirement: Envio que continua

O envio de vídeo DEVE (MUST) continuar de onde parou depois de uma queda de conexão.

Origem: implícito (um vídeo 8K passa de 1 GB)

#### Scenario: Queda no meio

- **WHEN** a conexão cai no meio do envio e a pessoa escolhe o mesmo arquivo outra vez
- **THEN** o envio continua do ponto em que parou
- **AND** o arquivo publicado é idêntico ao enviado

### Requirement: Sem conversão no servidor

O portal DEVE (MUST) publicar o vídeo como foi enviado, sem converter no servidor.

Origem: decidido

#### Scenario: Arquivo preservado

- **WHEN** o administrador envia um vídeo aceito
- **THEN** o arquivo publicado é idêntico ao enviado

### Requirement: Player próprio

Os vídeos 360 DEVE (MUST) tocar em um player do próprio portal, sem depender do YouTube.

Origem: decidido

#### Scenario: Assistir

- **WHEN** o visitante abre um vídeo 360 de um sítio
- **THEN** o vídeo toca dentro do portal e ele consegue girar a visão

### Requirement: Opção de ocultar as coordenadas

Cada sítio DEVE (MUST) ter uma opção para ocultar as coordenadas, desligada por padrão.

Origem: decidido

#### Scenario: Cadastro novo

- **WHEN** uma pessoa autorizada cadastra um sítio sem mexer na opção
- **THEN** as coordenadas e o botão de rota aparecem para o público

#### Scenario: Coordenadas ocultas

- **WHEN** a opção de ocultar está ligada e um visitante abre a página
- **THEN** a página não mostra as coordenadas, o ponto no mapa nem o botão de rota
- **AND** as coordenadas não aparecem no código da página nem em outra resposta pública do portal, inclusive dentro de um vídeo ou de uma foto

### Requirement: Mapa como tela inicial

O Dinotour DEVE (MUST) abrir em um mapa com um marcador para cada sítio de coordenadas públicas, ajustado para caber todos eles.

Origem: decidido (usar o código do Dinotour original e adaptar só o necessário)

#### Scenario: Abrir o Dinotour

- **WHEN** um visitante abre o Dinotour
- **THEN** ele vê o mapa com os sítios, e o nome de cada um aparece ao apontar o marcador

#### Scenario: Origem do desenho

- **WHEN** o mapa aparece
- **THEN** o desenho com relevo vem do OpenTopoMap, com o crédito dele e do OpenStreetMap à vista

#### Scenario: Sítio oculto

- **WHEN** um sítio tem as coordenadas ocultas
- **THEN** ele não aparece no mapa nem nos dados que a página recebe
- **AND** o visitante ainda o encontra na lista de sítios

### Requirement: Marcador por situação

O marcador do sítio sem vídeo e sem foto 360 DEVE (MUST) ser vermelho, diferente dos demais.

Origem: decidido

#### Scenario: Sítio sem mídia 360

- **WHEN** um sítio só tem foto normal ou não tem mídia
- **THEN** o marcador dele é vermelho
- **AND** a diferença também é dita em texto, para quem não distingue a cor

### Requirement: Cartão no mapa

O marcador DEVE (MUST) abrir, no próprio mapa, um cartão com foto, nome, descrição, rota e entrada para os vídeos e as fotos 360 do sítio.

Origem: decidido

#### Scenario: Abrir o cartão

- **WHEN** o visitante escolhe um marcador
- **THEN** o cartão mostra a foto, a descrição e o botão de rota
- **AND** o botão "Entrar em 360°" só aparece se houver foto 360, e o do vídeo, se houver vídeo pronto

### Requirement: Foto 360 em óculos de realidade virtual

O visitante com óculos de realidade virtual DEVE (MUST) poder abrir uma foto 360 dentro deles.

Origem: decidido (os vídeos em óculos ficam em outra mudança)

#### Scenario: Com óculos

- **WHEN** o visitante abre uma foto 360 em um aparelho com realidade virtual, por HTTPS
- **THEN** a tela oferece a entrada em realidade virtual

#### Scenario: Sem óculos

- **WHEN** o aparelho não tem realidade virtual
- **THEN** a foto 360 continua abrindo na tela, sem botão que não funciona

### Requirement: Cadastro em uma tela

O painel do Dinotour DEVE (MUST) reunir em uma tela o formulário de sítio novo, com foto e foto 360, e a tabela dos sítios com o que cada um tem.

Origem: decidido

#### Scenario: Sítio novo com fotos

- **WHEN** o administrador preenche nome, descrição e coordenadas, escolhe uma foto e uma foto 360 e salva
- **THEN** o sítio é publicado com as duas

#### Scenario: Tabela

- **WHEN** o administrador abre o painel do Dinotour
- **THEN** a tabela diz, para cada sítio, se há foto, foto 360 e vídeo, e dá acesso a editar e excluir

### Requirement: Importação do Dinotour original

O portal DEVE (MUST) ter um comando que importa os 26 sítios do Dinotour original, com descrição, coordenadas, fotos e foto 360, sem os vídeos.

Origem: decidido (os vídeos entram depois, pelo painel)

#### Scenario: Primeira importação

- **WHEN** alguém roda o comando com uma cópia do Dinotour original
- **THEN** os 26 sítios aparecem no portal com as fotos que tinham
- **AND** nenhum endereço do YouTube é importado

#### Scenario: Rodar de novo

- **WHEN** alguém roda o comando outra vez
- **THEN** nada é duplicado
- **AND** o que foi mudado no painel não é desfeito, e o sítio excluído não volta

#### Scenario: Lugar com as coordenadas ocultas

- **WHEN** o portal já tem um local ou um sítio com as coordenadas ocultas no mesmo lugar de um sítio a importar
- **THEN** o sítio entra com as coordenadas ocultas
