# turismo Specification

## Purpose

Reúne guias, locais visitáveis e roteiros, com a rota de cada local e o link opcional para o passeio em 360 graus.

## Requirements

### Requirement: Cadastro de locais

O portal DEVE (MUST) permitir cadastrar locais visitáveis, como pontos turísticos, restaurantes e sítios.

Origem: decidido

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

Origem: decidido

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

Origem: decidido

#### Scenario: Guia com perfil aprovado

- **WHEN** o visitante abre a lista de guias
- **THEN** ele vê o nome público, a apresentação e os roteiros de cada guia com perfil aprovado

#### Scenario: Guia sem perfil aprovado

- **WHEN** um guia ainda não tem o perfil aprovado
- **THEN** ele não aparece no site

### Requirement: Roteiro livre para qualquer guia

Qualquer guia DEVE (MUST) poder marcar que também faz um roteiro publicado, mesmo criado por outro.

Origem: decidido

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

### Requirement: Ocultar vale para o local e o sítio

Quando um local está ligado a um sítio do Dinotour, ocultar as coordenadas em um dos dois DEVE (MUST) escondê-las nos dois.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Oculto no sítio

- **WHEN** o sítio ligado a um local está com as coordenadas ocultas
- **THEN** a página do local também não as mostra

#### Scenario: Ligação desfeita

- **WHEN** alguém desfaz a ligação, ou exclui um dos dois, e as coordenadas estavam ocultas
- **THEN** o cadastro que fica continua com elas ocultas
- **AND** o portal avisa

### Requirement: Aprovação de roteiros

O roteiro de um guia DEVE (MUST) passar por aprovação, na criação e em cada mudança, e somente quem o criou DEVE (MUST) poder editá-lo.

Origem: decidido (aprovação); escolha do projeto (só o criador edita)

#### Scenario: Roteiro recusado

- **WHEN** um roteiro novo é recusado
- **THEN** ele não aparece no site
- **AND** o guia o abre com o que tinha digitado, para corrigir e enviar de novo

#### Scenario: Outro guia tenta editar

- **WHEN** um guia abre a edição do roteiro de outro
- **THEN** o portal nega o acesso

### Requirement: Limites do roteiro

O roteiro DEVE (MUST) ter de 2 a 20 pontos, cada um com o que fazer.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Um ponto só

- **WHEN** um guia envia um roteiro com um ponto
- **THEN** o portal recusa, explica o motivo e mantém o que foi digitado

#### Scenario: Mudar a ordem sem JavaScript

- **WHEN** o guia usa "Subir", "Descer", "Adicionar ponto" ou "Remover"
- **THEN** a tela volta com a mudança e tudo o que foi digitado, sem enviar nada

### Requirement: Guia que perde o papel

Quando o papel de guia é tirado, os roteiros publicados DEVEM (MUST) continuar no site, e os que nunca foram publicados DEVEM (MUST) ser apagados.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Papel de guia tirado

- **WHEN** o administrador tira o papel de um guia com um roteiro publicado e outro nunca aprovado
- **THEN** o publicado continua no site, sem esse guia na lista
- **AND** o outro é apagado

### Requirement: Exclusão de roteiro

Somente o administrador do portal e o da seção de turismo DEVEM (MUST) poder excluir roteiros.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Guia tenta excluir

- **WHEN** um guia tenta excluir um roteiro, mesmo criado por ele
- **THEN** o portal recusa

### Requirement: Listas do turismo

Locais, roteiros e guias DEVEM (MUST) aparecer em ordem alfabética, 24 por página, e os locais DEVEM (MUST) ter filtro por tipo.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Filtro

- **WHEN** o visitante escolhe "Restaurante" na lista de locais
- **THEN** ele vê somente os restaurantes

### Requirement: Foto do guia

O cadastro do guia DEVE (MUST) aceitar uma foto dele, opcional, que aparece na lista de guias e nas páginas dos roteiros que ele faz.

Origem: decidido (o guia tem foto); escolha do projeto, aberta a mudança (a foto é opcional)

#### Scenario: Foto aprovada

- **WHEN** a foto enviada pelo guia é aprovada
- **THEN** o visitante a vê na lista de guias e na página do roteiro que o guia faz

#### Scenario: Guia sem foto

- **WHEN** um guia com perfil aprovado não enviou foto
- **THEN** ele aparece no site normalmente, sem a foto

#### Scenario: Trocar ou remover

- **WHEN** o guia envia outra foto ou marca para remover a atual, e o envio é aprovado
- **THEN** o site passa a mostrar a nova, ou nenhuma
- **AND** o arquivo antigo é apagado

#### Scenario: Mudar só o texto

- **WHEN** o guia envia uma mudança no perfil sem mexer na foto
- **THEN** a foto continua a mesma

### Requirement: Aprovação da foto do guia

A foto do guia DEVE (MUST) passar por aprovação antes de aparecer no site, e até lá só o próprio guia e quem administra o turismo DEVEM (MUST) poder vê-la.

Origem: decidido (tudo o que o guia envia passa por aprovação)

#### Scenario: Foto esperando aprovação

- **WHEN** o guia envia uma foto nova
- **THEN** o site continua com a anterior, ou sem foto
- **AND** o endereço público da foto nova responde que ela não existe

#### Scenario: Quem aprova vê a foto

- **WHEN** quem administra o turismo abre a fila de aprovação
- **THEN** ele vê a foto de agora e a proposta

#### Scenario: Foto recusada

- **WHEN** o envio é recusado
- **THEN** o site não muda
- **AND** o arquivo recusado é apagado

#### Scenario: Outra pessoa tenta ver

- **WHEN** outro guia, um artesão ou quem administra outra seção abre o endereço da foto no painel
- **THEN** o portal nega o acesso

#### Scenario: Guia fora do site

- **WHEN** a conta do guia é desativada ou o papel é tirado
- **THEN** o endereço público da foto responde que ela não existe

### Requirement: Foto do guia enviada com segurança

O portal DEVE (MUST) conferir e regravar a foto do guia, sem os metadados, e recusar o arquivo que não for imagem aceita.

Origem: implícito (a regra de todas as imagens enviadas)

#### Scenario: Localização gravada na foto

- **WHEN** o guia envia uma foto com a localização do celular
- **THEN** o arquivo guardado não tem a localização

#### Scenario: Arquivo que não é imagem

- **WHEN** o guia envia um arquivo que não é imagem
- **THEN** o portal recusa, explica o motivo e nada é gravado

#### Scenario: Perfil de artesão

- **WHEN** um artesão envia uma foto pelo formulário do perfil
- **THEN** o perfil dele continua sem foto
