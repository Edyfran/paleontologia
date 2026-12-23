# Design

## Context

Login, papéis, aprovação e log já existem. `contas.Perfil` guarda os dados do artesão (nome público e apresentação). O portal ainda não recebe arquivos.

Esta mudança sai em duas issues: o cadastro e o painel (#5) e a página pública e o PDF (#6), descritos no fim, em "Página pública e PDF".

## Goals / Non-Goals

**Goals:** categorias, portfólios e imagens cadastrados pelo painel, com aprovação e log.

**Non-Goals:** excluir categoria ou portfólio não foi pedido.

## Decisions

### Dados (app `catalogo`)

- **`Categoria`** (`nome`, até 60, único sem diferenciar maiúsculas; `slug`, único, gerado na criação e que não muda ao renomear). Nome sem nenhuma letra ou número é recusado.
- **`Portfolio`** (`vinculo` de artesão, `categoria`, `descricao`, `links`, `imagens`), único por vínculo e categoria. Só guarda o que foi aprovado, como o `Perfil`. Um portfólio está aprovado quando tem `descricao`, que é obrigatória no envio. Some junto com o vínculo.
- **`links`**: lista JSON de até 5 endereços `http` ou `https`, de até 300 caracteres cada.
- **`imagens`**: lista JSON de até 12 itens `{"id", "descricao", "principal"}`, na ordem de exibição. Se há imagens, exatamente uma é a principal.
- **`Arquivo`** (`id` UUID, `portfolio`, `arquivo`, `criado_em`): o arquivo de uma imagem. O nome no disco é sorteado, e o nome original não é guardado.

### Contato público (`contas.Perfil`)

Telefone e redes são públicos, e o endereço só com a opção de publicar ligada, por decisão de 2026-12-23. O perfil do guia usa os mesmos campos, menos os do endereço.

- **`telefone`** (até 20): brasileiro, com DDD, 10 ou 11 dígitos, com ou sem `+55` ou `0` na frente, escrito com espaços, parênteses, ponto ou hífen. É gravado como `(83) 99999-0000` ou `(83) 3333-0000`.
- **`endereco`** (até 200): só no perfil de artesão. No de guia, o campo não aparece, e um envio com ele é recusado.
- **`publicar_endereco`** (falso por padrão): só no perfil de artesão. Desligada, o endereço fica só no painel, para o artesão e para quem aprova. Ligada sem endereço, o formulário volta com erro. Ligar passa pela aprovação. **Desligar vale na hora**, sem esperar aprovação, e o resto do envio segue para a fila. As telas públicas usam só `Perfil.endereco_publico`, que é vazio com a opção desligada.
- **`redes`**: lista JSON de até 5 endereços `http` ou `https`, de até 300 caracteres, com a mesma regra dos links do portfólio. No formulário, um por linha.
- Todos são opcionais e passam pela aprovação junto com o nome e a apresentação: `CAMPOS_ENVIO = ("nome_publico", "apresentacao", "telefone", "endereco", "publicar_endereco", "redes")`. Um envio pendente de antes desta mudança, sem os campos novos, continua valendo e não mexe neles.
- **Texto que engana é recusado:** link com usuário ou senha (`https://site.org@outro.org/`) e caracteres invisíveis ou de controle, nas redes, nos links do portfólio e no endereço.
- **Contato antigo não fica guardado:** quando um envio do perfil é aprovado ou recusado, o conteúdo dele é esvaziado. Fica só quem enviou, quem decidiu e quando.
- **O formulário avisa** que tudo o que for preenchido aparece no site para qualquer pessoa, menos o endereço, que depende da opção. Ao lado dela, lembra que quem trabalha em casa estaria publicando onde mora.
- O contato do artesão aparece na página do catálogo (#6). Até lá, fica só no painel.

### Aprovação

- O portfólio inteiro (descrição, links e imagens) é um envio só, pelo `aprovacao.servicos.enviar`, com `CAMPOS_ENVIO = ("descricao", "links", "imagens")`. Um envio novo substitui o pendente.
- `aprovacao` ganha pontos de extensão opcionais no alvo, sem conhecer o `catalogo`: conferência do conjunto (limites, uma principal, e todo `id` existe e é daquele portfólio), limpeza depois de enviar, aprovar ou recusar, e o nome do item no log.
- **Arquivos sem uso:** depois de enviar, aprovar ou recusar, o `Arquivo` que não está nem no conteúdo aprovado nem no envio pendente é apagado, do banco e do disco. O arquivo sai do disco só depois que a transação termina. Vale também quando o papel é tirado. Se o envio falhar, os arquivos recém-gravados são apagados.
- **Tirar o papel** trava também os portfólios, na ordem de `pk`, depois do perfil.
- **Fila de aprovação:** mostra a categoria, os links e as miniaturas com descrição e a marca de principal, no ar e propostas. Quem aprova precisa ver as imagens.

### Imagens enviadas

- Aceita JPEG, PNG e WebP, conferidos pelo conteúdo e não pelo nome, até 10 MB cada, com até 60 megapixels em JPEG e 25 em PNG e WebP, que gastam mais memória para abrir. JPEG com mais de 30 varreduras é recusado, porque serve para ocupar o servidor. Outro arquivo, arquivo corrompido ou imagem animada volta como erro no formulário.
- O servidor sempre regrava: corrige a rotação, reduz para no máximo 2000 px no lado maior, sem aumentar imagem pequena, e salva em JPEG sem metadados. **A localização gravada pelo celular some**, porque a foto pode ter sido feita na casa do artesão. Transparência vira fundo branco. O original não é guardado.
- **Processo separado:** a imagem é aberta em outro processo, com limite de 8 segundos e de memória. Se ele passar do limite, só aquele envio falha, com erro no formulário. Cada processo do portal abre uma imagem por vez. Quem espera mais de 20 segundos pela vez recebe um aviso para tentar de novo.
- **O portal atende os outros enquanto isso:** o Gunicorn roda com 4 linhas de execução por processo.
- **Só abre a imagem se o resto do formulário estiver certo** e o total não passar de 12.
- **Temporários:** o que o Django grava durante o envio fica em `media/temporarios/`, esvaziada quando o contêiner sobe.
- **Sobras:** o comando `python manage.py apagar_arquivos_sobrando` apaga os temporários e as imagens sem linha no banco com mais de um dia, que só existem se um processo morrer no meio. Precisa ser agendado, como o do log.
- Pillow entra em `requirements.txt` com versão fixa.
- O Nginx aceita corpo de até 32 MB em `/painel/portfolio/`; no resto, continua o padrão. Nesse endereço, cada visitante faz no máximo 60 pedidos por minuto, com folga de 20, e 5 ao mesmo tempo.
- **`/painel/imagens/<uuid>/`** entrega o arquivo, só por GET, a quem é dono do portfólio e a quem administra a seção de artesãos. Outros recebem 403, e `id` inexistente, 404. Responde `image/jpeg` com `X-Content-Type-Options: nosniff` e sem cache compartilhado.

### Telas

| Endereço | Uso | Quem |
| --- | --- | --- |
| `/painel/categorias/` | lista, em ordem alfabética | administra `artesaos` |
| `/painel/categorias/nova/` | cria (`nome`) | administra `artesaos` |
| `/painel/categorias/<id>/` | renomeia (`nome`) | administra `artesaos` |
| `/painel/portfolio/<id do vínculo>/` | painel do artesão; `?categoria=<slug>` escolhe o portfólio | dono do vínculo |
| `/painel/portfolio/<id do vínculo>/novo/` | cria o portfólio (`categoria`, com o slug) | dono do vínculo |
| `/painel/imagens/<uuid>/` | imagem | dono e quem administra `artesaos` |

- **"Administrador" que cria categoria** é o do portal ou o da seção de artesãos.
- **Criar o portfólio** só abre um portfólio vazio, que não aparece em lugar nenhum, e leva a `?categoria=<slug>`. Categoria repetida volta com 200 e o erro "Você já tem um portfólio nesta categoria.". A lista de escolha mostra todas as categorias.
- **Painel do artesão:** no alto, os dados pessoais (nome público e apresentação aprovados, com o link para editar), iguais em qualquer categoria. Abaixo, a escolha da categoria entre os portfólios que ele tem e o formulário do escolhido. Sem `?categoria`, abre o primeiro em ordem alfabética. Categoria em que ele não tem portfólio responde 404. Sem nenhum portfólio, convida a criar.
- **Formulário (POST no mesmo endereço, com `?categoria=`):** `descricao` (obrigatória, até 2.000), `links` (um por linha), e as imagens. Começa pelo envio pendente, ou pelo aprovado se não houver.
  - Cada imagem já existente: `imagem-<uuid>-descricao` (até 300, opcional) e `imagem-<uuid>-remover` (caixa). Se os campos dela não vierem, ela fica como está.
  - Três lugares para imagens novas: `nova-1-arquivo`, `nova-1-descricao`, até `nova-3-...`. Descrição sem arquivo é ignorada.
  - `principal`: o `<uuid>` ou `nova-1` a `nova-3`. Se faltar, ou apontar para imagem removida, continua a principal atual; sem ela, vale a primeira.
  - Mais de 12 no total volta com erro. Se outra aba mudou o portfólio e uma imagem sumiu, volta com a mensagem para recarregar a página, sem gravar nada.
- Menu: "Categorias" para quem administra `artesaos`, "Meus portfólios" para o artesão.

### Log

| Ação | `acao` | `item` | `detalhe` | `secao` |
| --- | --- | --- | --- | --- |
| Criar categoria | `criou` | `Categoria <nome>` | | `artesaos` |
| Renomear, se mudou | `alterou` | `Categoria <nome novo>` | `antes: <nome antigo>` | `artesaos` |
| Criar portfólio | `criou` | `<usuário> (portfólio de <categoria>)` | | `artesaos` |
| Enviar, aprovar, recusar | como já é | `<usuário> (portfólio de <categoria>)` | campos que mudam | `artesaos` |

## Risks / Trade-offs

- Depois de uma recusa, o formulário volta ao que está aprovado, e as imagens novas precisam ser enviadas de novo.
- Enquanto um PDF é refeito, quem clica vê o aviso em vez do arquivo. É o preço de nunca entregar um dado que o artesão já retirou.
- Quem já baixou um PDF continua com ele. O formulário do perfil avisa isso.

## Página pública e PDF (#6)

### O que é público

Um portfólio está no site quando tem `descricao`, o vínculo é de artesão, a conta está ativa e o perfil tem `nome_publico`. A regra fica em um lugar só, `catalogo.publico.publicados()`, e valem por ela as páginas, as imagens e os PDFs. Nada de `Envio` é lido ali.

### Dados novos

- **`contas.Perfil.email_publico`** (até 254, `EmailField`) e **`contas.Perfil.whatsapp`** (como `telefone`): opcionais, só no perfil de artesão, como o endereço; em um perfil de guia, o envio é recusado. Entram em `CAMPOS_ENVIO`. O formulário não preenche o e-mail com o da conta. Vazio, some.
- O aviso do formulário passa a dizer que os dados também entram no PDF do catálogo e que quem já baixou continua com ele.
- **`Categoria.cor`**: `terracota`, `ocre`, `verde`, `azul` ou `roxo`, escolhida ao criar e ao renomear. O formulário de categoria nova sugere a menos usada. A migração distribui as cores entre as categorias que já existem, em ordem alfabética, na ordem acima e em ciclo, e pode ser desfeita. Sem cor, ou com cor fora da lista, o formulário volta com erro. As cores em si ficam no CSS e no arquivo de estilo do PDF.
- **`Arquivo.miniatura`**: JPEG de até 640 px no lado maior, sem aumentar imagem menor, em `portfolios/`, feito no mesmo processo separado que regrava a imagem, e apagado junto com ela. Vazio nas imagens de antes: aí vale a imagem inteira.
- **`Credito`** (`grupo` `equipe` ou `realizador`, `nome` até 120, `imagem` opcional, `ordem`): quem aparece nas duas últimas páginas do PDF. A imagem passa pelo mesmo `processar`, até 10 MB, e o arquivo antigo sai do disco ao trocar ou excluir. É guardada em `media/catalogo-creditos/`. No máximo 30 por grupo.
- **`PdfGuardado`** (`categoria`, única, vazia no completo; `impressao`; `arquivo`; `criado_em`). O arquivo tem nome sorteado em `media/catalogo/`.

### Endereços públicos

Só GET e HEAD, com `Cache-Control: no-cache`, para o que saiu do ar sumir no pedido seguinte.

| Endereço | O que mostra |
| --- | --- |
| `/artesanato/` | categorias com ao menos um artesão no site, em ordem alfabética, com a cor, o nome e o número de artesãos; link para o PDF completo, se houver algum |
| `/artesanato/<slug>/` | os artesãos da categoria, em quadros, por nome, 12 por página (`?pagina=`, com a mesma regra das páginas do turismo); link para o PDF dela |
| `/artesanato/imagens/<uuid>/` | a imagem grande com a descrição, o nome do artesão e a volta para a categoria |
| `/artesanato/imagens/<uuid>.jpg` | o arquivo |
| `/artesanato/imagens/<uuid>/miniatura.jpg` | a miniatura |
| `/artesanato/catalogo.pdf` | o PDF completo |
| `/artesanato/<slug>/catalogo.pdf` | o PDF da categoria |

- Categoria sem ninguém no site abre com 200 e "Nenhum artesão publicado ainda.", sem link de PDF, e não entra na lista. O PDF dela, e o completo sem nenhum artesão, respondem 404. Slug que não existe, 404.
- **Quadro do artesão:** imagem principal grande, nome, apresentação, descrição, links do portfólio, as outras imagens em miniatura, e o contato (WhatsApp, telefone, e-mail, redes e `endereco_publico`). O que está vazio não deixa rótulo. WhatsApp abre `https://wa.me/55...`; e-mail, `mailto:`. Links de fora com `rel="noopener noreferrer nofollow"`.
- **Imagem:** pública só se o `id` está em `imagens` do portfólio aprovado e o portfólio está no site. Senão, 404, também para o dono e para quem administra, que usam o endereço do painel. `alt` é a descrição ou, sem ela, "Trabalho de <nome>".
- Os arquivos saem por `config.comum.entregar`. O Nginx ganha `location` internos para `portfolios/` e `catalogo/`, sem alcançar o resto de `media/`.
- "Artesanato" entra no menu público.

### Painel de equipe e realizadores

`/painel/catalogo/` lista os dois grupos, com botões para incluir (`/painel/catalogo/novo/`), alterar (`/painel/catalogo/<id>/`) e excluir (`/painel/catalogo/<id>/excluir/`, POST depois de confirmar na tela). Campos: `grupo`, `nome`, `ordem` (número de 0 a 999), `imagem` e, se já houver uma, `remover_imagem`. A imagem aparece no painel por `/painel/catalogo/<id>/imagem.jpg`. Tudo só para quem administra `artesaos`, com link "Equipe e realizadores" no menu. O formulário avisa que o nome e a imagem saem no PDF público e que é preciso ter autorização de cada pessoa e instituição.

Log, na seção `artesaos`: `criou`, `alterou` (com os nomes dos campos em `detalhe`) e `excluiu`, com `item` "Equipe do catálogo: <nome>" ou "Realizador do catálogo: <nome>". Categoria com cor trocada: `alterou`, `Categoria <nome>`, `detalhe` "cor: <nova>"; se o nome também muda, "antes: <antigo>; cor: <nova>".

### O PDF

- **WeasyPrint**, que monta o PDF a partir de um template HTML e CSS do Django. A imagem Docker e a verificação no GitHub instalam a biblioteca Pango, de que ele precisa. A fonte JetBrains Mono, livre e a mesma do modelo, fica em `catalogo/fontes/` com a licença.
- **Páginas,** em A4 deitado: capa com o título "Catálogo digital" e "Artesanato de Sousa"; índice das categorias com a cor e o link para a página (só no completo); em cada categoria, uma folha de abertura e uma ficha por artesão, por nome; por fim, a equipe e os realizadores, se houver.
- **Ficha:** a principal à esquerda; à direita, o nome, a categoria com a pegada na cor dela, a descrição, as três primeiras das outras imagens e o contato. O tamanho da letra sai do comprimento da descrição, sem montar a folha duas vezes; se não couber, continua na folha seguinte; nada é cortado. Sem imagem, o texto ocupa a folha inteira. As imagens entram reduzidas, para o arquivo ser leve.
- **Artes** em `templates/catalogo/pdf/arte/`: `capa.svg`, `pegada.svg` e `faixa.svg`, desenhadas para o projeto. Trocar o arquivo e subir `VERSAO` troca a arte.
- **Nada de fora:** o WeasyPrint só abre, por um buscador próprio, as artes, as fontes e as imagens daquele catálogo. Qualquer outro endereço é recusado, e todo texto é escapado pelo Django.

### Quando o PDF é refeito

- `catalogo.pdf.dados(categoria=None)` (sem categoria, o completo) devolve, em listas e textos simples, tudo o que o PDF mostra. O template só recebe isso. A `impressao` é o SHA-256 desses dados com `VERSAO`, que muda quando o desenho muda.
- `catalogo.pdf.atualizar()` refaz só os PDFs cuja impressão não bate, apaga os que não têm mais ninguém e troca o arquivo depois que o novo está pronto. Uma trava no banco deixa um só trabalhar por vez; quem não a consegue sai sem erro. Ao terminar, confere de novo, para pegar o que mudou no meio. É o que roda `python manage.py gerar_catalogos`.
- `catalogo.pdf.pedir()` chama `catalogo.pdf.iniciar_processo()`, que roda o comando em outro processo (`gerar_catalogos --espera 10`), em prioridade baixa, sem segurar o pedido, com limite de 10 minutos. É chamado depois que a transação termina, quando muda ou some um `Perfil` de artesão, um `Portfolio`, uma `Categoria`, um `Credito`, um vínculo de artesão ou a conta dele. Se nada público mudou, não inicia nada. Várias mudanças na mesma transação pedem uma vez só. O comando pega a trava e espera 10 segundos antes de ler o catálogo, para juntar aprovações seguidas em uma geração.
- **No download,** o portal compara a impressão guardada com a de agora. Se não bate, responde 503 com `Retry-After: 30`, uma página que diz que o PDF está sendo atualizado, e pede a atualização de novo, no máximo uma vez por minuto em cada processo do portal. Assim uma falha se conserta sozinha, sem agendamento.
- O arquivo baixado se chama `catalogo-artesanato.pdf` ou `catalogo-<slug>.pdf`.
- `apagar_arquivos_sobrando` também limpa `catalogo/` e `catalogo-creditos/`.
