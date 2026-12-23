# catalogo-artesaos Specification

## Purpose

Permite cadastrar artesãos por categoria e mostrar o trabalho deles em páginas públicas e em PDFs prontos para baixar.

## Requirements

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

Origem: decidido (dito em ligação e confirmado por escrito em 2026-12-23)

#### Scenario: Segunda categoria

- **WHEN** um artesão com portfólio em crochê cria outro em tecido
- **THEN** os dois existem ligados ao mesmo cadastro

#### Scenario: Categoria repetida

- **WHEN** um artesão com portfólio em crochê tenta criar outro em crochê
- **THEN** o portal recusa e explica o motivo

### Requirement: Conteúdo do portfólio

O portfólio DEVE (MUST) aceitar descrição, links, a foto do artesão e até três fotos de produtos, cada uma com descrição.

Origem: decidido (três fotos de produtos por categoria do artesão, em 2026-12-23); escolha do projeto, a partir do catálogo (a foto grande é a do artesão, enviada em cada portfólio, e a marcação de principal deixa de existir)

#### Scenario: Imagem com descrição

- **WHEN** o artesão envia uma foto de produto com descrição
- **THEN** o portfólio guarda a imagem e a descrição

#### Scenario: Quarta foto

- **WHEN** um portfólio com três fotos de produtos recebe mais uma, sem remover nenhuma
- **THEN** o portal recusa e explica o limite

#### Scenario: Foto do artesão

- **WHEN** o artesão envia a sua foto e as três de produtos
- **THEN** as quatro vão juntas para aprovação, e a dele não conta nas três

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

Origem: decidido (dito em ligação e confirmado por escrito em 2026-12-23)

#### Scenario: Troca de categoria

- **WHEN** o artesão troca a categoria de crochê para tecido
- **THEN** o painel mostra o portfólio de tecido
- **AND** os dados pessoais continuam os mesmos

### Requirement: E-mail e WhatsApp do artesão

O perfil do artesão DEVE (MUST) aceitar um e-mail público e um WhatsApp, os dois opcionais e com aprovação. O e-mail com que a pessoa entra no portal nunca aparece no site.

Origem: decidido (o e-mail público); escolha do coordenador do projeto, a partir do modelo do catálogo (WhatsApp separado do telefone)

#### Scenario: E-mail publicado

- **WHEN** um artesão preenche o e-mail público e o envio é aprovado
- **THEN** o e-mail aparece na página da categoria dele

#### Scenario: E-mail da conta

- **WHEN** um artesão tem e-mail na conta e deixa o e-mail público em branco
- **THEN** nenhuma página pública nem PDF mostra o e-mail da conta

### Requirement: Cor da categoria

Cada categoria DEVE (MUST) ter uma cor, escolhida pelo administrador entre as cinco do modelo do catálogo, e o nome dela DEVE (MUST) aparecer sempre junto da cor.

Origem: escolha do coordenador do projeto, a partir do modelo do catálogo

#### Scenario: Troca de cor

- **WHEN** o administrador troca a cor de uma categoria
- **THEN** a página e os PDFs passam a usar a cor nova
- **AND** a troca fica no log

### Requirement: Página pública da categoria

Cada categoria DEVE (MUST) ter uma página com os seus artesãos em sequência, em quadros retangulares.

Origem: decidido (dito em ligação e confirmado por escrito em 2026-12-23)

#### Scenario: Artesão em duas categorias

- **WHEN** um artesão tem portfólio aprovado em crochê e em tecido
- **THEN** ele aparece nas duas páginas, cada uma com o seu portfólio

#### Scenario: Abrir imagem

- **WHEN** o visitante clica em uma imagem
- **THEN** a imagem abre com a descrição

#### Scenario: Só o que foi aprovado

- **WHEN** um artesão tem um envio pendente, com texto e imagem novos
- **THEN** a página, o endereço da imagem e o PDF não mostram nada do envio

#### Scenario: Papel retirado

- **WHEN** o papel de artesão é retirado ou a conta é desativada
- **THEN** o artesão e as imagens dele somem do site no pedido seguinte

### Requirement: Páginas no padrão do catálogo

As páginas públicas do artesanato DEVEM (MUST) ter a aparência do modelo aprovado, tirado do catálogo de referência: capa e índice na entrada, abertura e fichas em cada categoria. O cabeçalho e o rodapé do portal continuam.

Origem: decidido (o modelo como padrão da página, em 2026-12-23); escolha do projeto (como o padrão se adapta aos dados do cadastro e ao celular)

#### Scenario: Capa e índice

- **WHEN** um visitante abre a página do artesanato
- **THEN** ele vê a capa com o título "Catálogo digital Artesanato de Sousa"
- **AND** o índice traz cada categoria com artesãos, com a pegada na cor dela e o link para a página dela

#### Scenario: Abertura da categoria

- **WHEN** um visitante abre uma categoria com 13 artesãos
- **THEN** a página abre com a pegada, o nome, as técnicas e "13 artesãos neste capítulo", em qualquer página da lista
- **AND** um link volta para o índice

#### Scenario: Ficha do artesão

- **WHEN** um portfólio tem a foto do artesão, três fotos de produtos e todos os contatos
- **THEN** a ficha traz as quatro fotos, o nome, a categoria, a descrição e cada contato com o seu ícone e o nome dele para quem usa leitor de tela

#### Scenario: Sem a foto do artesão

- **WHEN** um portfólio não tem a foto do artesão
- **THEN** o quadro dela mostra a pegada da categoria, como no PDF

#### Scenario: Foto deitada

- **WHEN** a foto do artesão é mais larga do que alta
- **THEN** ela aparece inteira na ficha, e a moldura acompanha o tamanho dela

#### Scenario: Categoria nova

- **WHEN** o administrador cria uma sexta categoria, sem técnicas, e ela ganha um artesão
- **THEN** ela entra no índice e tem abertura e fichas como as outras, com a pegada na cor escolhida

### Requirement: PDF pronto para baixar

O portal DEVE (MUST) oferecer um PDF por categoria e um completo, guardados e não gerados a cada clique.

Origem: decidido (dito em ligação e confirmado por escrito em 2026-12-23)

#### Scenario: PDF completo

- **WHEN** um artesão está em duas categorias e o visitante baixa o PDF completo
- **THEN** o PDF vem separado por categoria e o artesão aparece nas duas

#### Scenario: Dois downloads seguidos

- **WHEN** dois visitantes baixam o mesmo PDF sem mudança no catálogo
- **THEN** os dois recebem o mesmo arquivo guardado

### Requirement: Ficha do artesão no PDF

A ficha DEVE (MUST) seguir o catálogo de referência: a foto do artesão em destaque, nome, categoria, descrição, as fotos de produtos e o contato público.

Origem: decidido (o catálogo como referência visual e três fotos de produtos)

#### Scenario: Ficha completa

- **WHEN** um portfólio tem a foto do artesão e três fotos de produtos
- **THEN** a ficha traz as quatro

#### Scenario: Fotos faltando

- **WHEN** um portfólio não tem a foto do artesão nem as de produtos
- **THEN** a ficha sai completa no resto, sem moldura vazia nem texto de exemplo

#### Scenario: Endereço não publicado

- **WHEN** um artesão tem endereço aprovado e a opção de publicar desligada
- **THEN** o PDF não traz o endereço

### Requirement: Abertura da categoria no PDF

Cada categoria DEVE (MUST) ter no PDF uma página de abertura com a cor, o nome, as técnicas e o número de artesãos.

Origem: decidido (o catálogo como referência visual)

#### Scenario: Técnicas

- **WHEN** o administrador preenche as técnicas de "Têxtil" com "Crochê, Macramê"
- **THEN** a abertura de "Têxtil" mostra as duas e quantos artesãos há na categoria

### Requirement: PDF sempre em dia

O portal DEVE (MUST) refazer os PDFs afetados sozinho quando o que é público muda, e NÃO DEVE (MUST NOT) entregar um PDF que não corresponde ao que está no site.

Origem: escolha do coordenador do projeto, aberta a mudança pelo usuário

#### Scenario: Só o que mudou

- **WHEN** um portfólio de crochê muda e é aprovado
- **THEN** o PDF de crochê e o completo são refeitos, e os das outras categorias continuam os mesmos

#### Scenario: Várias aprovações seguidas

- **WHEN** três portfólios são aprovados em poucos segundos
- **THEN** o PDF completo é refeito uma vez só

#### Scenario: Dado retirado

- **WHEN** um artesão desliga a opção de publicar o endereço e alguém pede o PDF antes de ele ser refeito
- **THEN** o portal avisa que o PDF está sendo atualizado e não entrega o antigo

### Requirement: Equipe e realizadores

O administrador DEVE (MUST) poder cadastrar quem desenvolveu o catálogo e as instituições realizadoras, com nome e imagem, e o PDF DEVE (MUST) trazer uma página de cada grupo que tiver alguém.

Origem: escolha do coordenador do projeto, a partir do modelo do catálogo

#### Scenario: Sem ninguém cadastrado

- **WHEN** não há ninguém na equipe
- **THEN** o PDF sai sem a página da equipe

#### Scenario: Final do catálogo

- **WHEN** há equipe e realizadores cadastrados
- **THEN** o PDF termina com "Quem desenvolveu este livro", com a foto e o nome de cada pessoa, e depois "Realizadores", com as logos direto no fundo da folha, em linha, como no catálogo de referência

### Requirement: Equipe e realizadores na página

A página do artesanato DEVE (MUST) terminar como o catálogo de referência, com "Quem desenvolveu este livro" e "Realizadores", a partir dos mesmos cadastros do PDF.

Origem: escolha do coordenador do projeto, em 2026-12-23, aberta a mudança pelo usuário

#### Scenario: As duas partes

- **WHEN** há equipe e realizadores cadastrados e um visitante abre a página do artesanato
- **THEN** depois do índice vêm a equipe, com a foto e o nome de cada pessoa, e os realizadores, com a logo de cada um

#### Scenario: Grupo vazio na página

- **WHEN** um dos grupos não tem ninguém
- **THEN** a parte dele não aparece

#### Scenario: Pessoa excluída

- **WHEN** o administrador exclui uma pessoa ou troca a imagem dela
- **THEN** o nome e a imagem antiga saem do site no pedido seguinte

#### Scenario: Aviso no cadastro

- **WHEN** o administrador abre o formulário de equipe e realizadores
- **THEN** ele lê que o nome e a imagem aparecem no site e no PDF, e que é preciso ter autorização

### Requirement: Índice com links no PDF

O índice do PDF completo DEVE (MUST) levar à folha de apresentação de cada categoria, e as folhas de apresentação e as fichas DEVEM (MUST) voltar ao índice.

Origem: decidido (índice com links para a folha de apresentação de cada categoria, em 2026-12-23); escolha do projeto (a volta ao índice, como na página)

#### Scenario: Do índice à categoria

- **WHEN** alguém clica em uma categoria no índice do PDF completo
- **THEN** o PDF abre na folha de apresentação dela

#### Scenario: Volta ao índice

- **WHEN** alguém clica em "Índice" em uma folha de apresentação ou em uma ficha do PDF completo
- **THEN** o PDF volta para a folha do índice

#### Scenario: PDF de uma categoria

- **WHEN** alguém abre o PDF de uma categoria, que não tem índice
- **THEN** nenhuma folha oferece a volta ao índice

#### Scenario: Contatos

- **WHEN** uma ficha tem WhatsApp, telefone, e-mail e rede
- **THEN** cada um é um link que abre o aplicativo ou o endereço

### Requirement: Artesãos de exemplo

O portal DEVE (MUST) ter um comando que carrega dois artesãos inventados em cada uma das cinco categorias do catálogo, e outro que apaga todos, e NÃO DEVE (MUST NOT) carregá-los em produção por engano.

Origem: decidido (dois por categoria, todos falsos); escolha do coordenador do projeto (os comandos e a proteção)

#### Scenario: Carregar e apagar

- **WHEN** alguém roda o comando de carregar em um portal de teste e depois o de apagar
- **THEN** os dez aparecem no site com fotos geradas, e depois não sobra nada deles, no banco nem no disco

#### Scenario: Em produção

- **WHEN** alguém roda o comando de carregar sem a permissão na configuração
- **THEN** o comando recusa e não grava nada

#### Scenario: Cadastro de verdade

- **WHEN** há artesãos de verdade no portal e alguém apaga os exemplos
- **THEN** os de verdade e as categorias continuam como estavam
