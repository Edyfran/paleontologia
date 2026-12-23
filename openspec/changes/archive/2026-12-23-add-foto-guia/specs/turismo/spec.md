## ADDED Requirements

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
