# Spec Delta

## Purpose

Permite cadastrar artesãos por categoria e mostrar o trabalho deles em páginas públicas e em PDFs prontos para baixar.

## ADDED Requirements

### Requirement: Categorias cadastráveis

Somente o administrador DEVE (MUST) poder criar categorias, em lista simples e sem subcategorias.

Origem: decidido

#### Scenario: Categoria nova

- **WHEN** o administrador cria a categoria "Xilogravura"
- **THEN** ela fica disponível na hora para os artesãos escolherem

#### Scenario: Artesão tenta criar

- **WHEN** um artesão tenta criar uma categoria
- **THEN** o portal recusa

### Requirement: Contato público do artesão

O perfil do artesão DEVE (MUST) aceitar telefone, endereço e redes. Depois de aprovados, telefone e redes são públicos, e o endereço só é público com a opção de publicar ligada, que vem desligada.

Origem: decidido

#### Scenario: Contato enviado

- **WHEN** um artesão preenche telefone, endereço e redes e o envio é aprovado
- **THEN** o perfil aprovado passa a ter os três

#### Scenario: Aviso no formulário

- **WHEN** um artesão abre o formulário do perfil
- **THEN** ele lê que o que preencher aparece no site para qualquer pessoa

#### Scenario: Endereço sem a opção ligada

- **WHEN** um artesão preenche o endereço e não liga a opção de publicar
- **THEN** o endereço aprovado não aparece em nenhuma página pública

#### Scenario: Desligar a opção

- **WHEN** um artesão com o endereço publicado desliga a opção
- **THEN** o endereço sai do site na hora, sem esperar aprovação

#### Scenario: Sem contato

- **WHEN** um artesão deixa os três em branco
- **THEN** o envio é aceito

### Requirement: Um portfólio por categoria

Um artesão DEVE (MUST) poder ter vários portfólios, no máximo um em cada categoria.

Origem: ligação

#### Scenario: Segunda categoria

- **WHEN** um artesão com portfólio em crochê cria outro em tecido
- **THEN** os dois existem ligados ao mesmo cadastro

#### Scenario: Categoria repetida

- **WHEN** um artesão com portfólio em crochê tenta criar outro em crochê
- **THEN** o portal recusa e explica o motivo

### Requirement: Conteúdo do portfólio

O portfólio DEVE (MUST) aceitar descrição, links e imagens, e cada imagem DEVE (MUST) aceitar descrição e a marcação de principal.

Origem: ligação

#### Scenario: Imagem com descrição

- **WHEN** o artesão envia uma imagem com descrição e a marca como principal
- **THEN** o portfólio guarda a imagem, a descrição e a marcação

### Requirement: Portfólio passa por aprovação

Tudo o que o artesão muda no portfólio DEVE (MUST) passar por aprovação antes de valer.

Origem: decidido

#### Scenario: Envio e aprovação

- **WHEN** o artesão envia um portfólio alterado
- **THEN** o que estava aprovado continua valendo
- **AND** o novo só vale depois que quem administra a seção aprovar

### Requirement: Imagem enviada com segurança

O portal DEVE (MUST) aceitar somente imagens de verdade, retirar delas a localização e outros metadados, e só mostrar uma imagem não aprovada ao dono e a quem aprova.

Origem: implícito

#### Scenario: Foto com localização

- **WHEN** o artesão envia uma foto com a localização gravada pelo celular
- **THEN** a imagem guardada não tem a localização

#### Scenario: Arquivo que não é imagem

- **WHEN** alguém envia outro tipo de arquivo com nome de imagem
- **THEN** o portal recusa e explica o motivo

#### Scenario: Imagem pendente

- **WHEN** outro artesão ou um visitante abre o endereço de uma imagem que espera aprovação
- **THEN** o portal nega o acesso

### Requirement: Edição por categoria no painel

O painel DEVE (MUST) manter os dados pessoais fixos e trocar somente o portfólio exibido quando o artesão escolhe outra categoria.

Origem: ligação

#### Scenario: Troca de categoria

- **WHEN** o artesão troca a categoria de crochê para tecido
- **THEN** o painel mostra o portfólio de tecido
- **AND** os dados pessoais continuam os mesmos

### Requirement: Página pública da categoria

Cada categoria DEVE (MUST) ter uma página com os seus artesãos em sequência, em quadros retangulares.

Origem: ligação

#### Scenario: Artesão em duas categorias

- **WHEN** um artesão tem portfólio aprovado em crochê e em tecido
- **THEN** ele aparece nas duas páginas, cada uma com o seu portfólio

#### Scenario: Abrir imagem

- **WHEN** o visitante clica em uma imagem
- **THEN** a imagem abre com a descrição

### Requirement: PDF pronto para baixar

O portal DEVE (MUST) oferecer um PDF por categoria e um completo, só com as imagens principais, guardados e não gerados a cada clique.

Origem: ligação

#### Scenario: PDF completo

- **WHEN** um artesão está em duas categorias e o visitante baixa o PDF completo
- **THEN** o PDF vem separado por categoria e o artesão aparece nas duas

#### Scenario: Só imagens principais

- **WHEN** um portfólio tem uma imagem principal e três comuns
- **THEN** o PDF traz somente a principal

#### Scenario: Dois downloads seguidos

- **WHEN** dois visitantes baixam o mesmo PDF sem mudança no catálogo
- **THEN** os dois recebem o mesmo arquivo guardado
