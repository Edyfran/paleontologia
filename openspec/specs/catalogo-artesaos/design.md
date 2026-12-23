# Design

## Context

O artesão é um `contas.Vinculo` com papel `artesao` na seção `artesaos`, e o `contas.Perfil` dele passa por aprovação. O modelo do catálogo foi um PDF de referência, usado só para o desenho: ele, os nomes, os telefones e as fotos de pessoas não podem entrar no repositório, que é público. As ilustrações e os logos podem.

## Goals / Non-Goals

**Goals:** categorias, portfólios e imagens cadastrados pelo painel, com aprovação e log; páginas públicas e PDFs no padrão do catálogo de referência.

**Non-Goals:** excluir categoria ou portfólio não foi pedido.

## Decisions

### Dados (app `catalogo`)

- **`Categoria`** (`nome`, até 60, único sem diferenciar maiúsculas; `slug`, único, gerado na criação e que não muda ao renomear). Nome sem nenhuma letra ou número é recusado.
- **`Portfolio`** (`vinculo` de artesão, `categoria`, `descricao`, `links`, `imagens`), único por vínculo e categoria. Só guarda o que foi aprovado, como o `Perfil`. Um portfólio está aprovado quando tem `descricao`, que é obrigatória no envio. Some junto com o vínculo.
- **`links`**: lista JSON de até 5 endereços `http` ou `https`, de até 300 caracteres cada.
- **`imagens`**: lista JSON de até 3 itens `{"id", "descricao"}`, as fotos de produtos, na ordem de exibição.
- **`foto`**: o `id` (texto) do `Arquivo` com a foto do artesão, ou vazio. É do portfólio, e não do perfil: quem está em duas categorias pode aparecer fazendo cada trabalho.
- **`Arquivo`** (`id` UUID, `portfolio`, `arquivo`, `criado_em`): o arquivo de uma imagem. O nome no disco é sorteado, e o nome original não é guardado.

### Contato público (`contas.Perfil`)

Telefone e redes são públicos, e o endereço só com a opção de publicar ligada, por decisão de 2026-12-23. O perfil do guia usa os mesmos campos, menos os do endereço.

- **`telefone`** (até 20): brasileiro, com DDD, 10 ou 11 dígitos, com ou sem `+55` ou `0` na frente, escrito com espaços, parênteses, ponto ou hífen. É gravado como `(83) 99999-0000` ou `(83) 3333-0000`.
- **`endereco`** (até 200): só no perfil de artesão. No de guia, o campo não aparece, e um envio com ele é recusado.
- **`publicar_endereco`** (falso por padrão): só no perfil de artesão. Desligada, o endereço fica só no painel, para o artesão e para quem aprova. Ligada sem endereço, o formulário volta com erro. Ligar passa pela aprovação. **Desligar vale na hora**, sem esperar aprovação, e o resto do envio segue para a fila. As telas públicas usam só `Perfil.endereco_publico`, que é vazio com a opção desligada.
- **`redes`**: lista JSON de até 5 endereços `http` ou `https`, de até 300 caracteres, com a mesma regra dos links do portfólio. No formulário, um por linha.
- Todos são opcionais e passam pela aprovação junto com o nome e a apresentação: `CAMPOS_ENVIO`, com `email_publico`, `whatsapp` e `cidade`, descritos em "Dados do catálogo público". Um envio pendente sem algum dos campos vale e não mexe nele.
- **Texto que engana é recusado:** link com usuário ou senha (`https://site.org@outro.org/`) e caracteres invisíveis ou de controle, nas redes, nos links do portfólio e no endereço.
- **Contato antigo não fica guardado:** quando um envio do perfil é aprovado ou recusado, o conteúdo dele é esvaziado. Fica só quem enviou, quem decidiu e quando.
- **O formulário avisa** que tudo o que for preenchido aparece no site para qualquer pessoa, menos o endereço, que depende da opção. Ao lado dela, lembra que quem trabalha em casa estaria publicando onde mora.
- O contato do artesão aparece na página da categoria e no PDF.

### Aprovação

- O portfólio inteiro (descrição, links, foto do artesão e imagens) é um envio só, pelo `aprovacao.servicos.enviar`, com `CAMPOS_ENVIO = ("descricao", "links", "foto", "imagens")`. Um envio novo substitui o pendente.
- `aprovacao` ganha pontos de extensão opcionais no alvo, sem conhecer o `catalogo`: conferência do conjunto (limites, e todo `id` existe, é daquele portfólio e aparece uma vez só, contando a foto), limpeza depois de enviar, aprovar ou recusar, e o nome do item no log.
- **Arquivos sem uso:** depois de enviar, aprovar ou recusar, o `Arquivo` que não está nem no conteúdo aprovado nem no envio pendente é apagado, do banco e do disco. O arquivo sai do disco só depois que a transação termina. Vale também quando o papel é tirado. Se o envio falhar, os arquivos recém-gravados são apagados.
- **Tirar o papel** trava também os portfólios, na ordem de `pk`, depois do perfil.
- **Fila de aprovação:** mostra a categoria, os links, a foto do artesão e as miniaturas com descrição, no ar e propostas. Quem aprova precisa ver as imagens.

### Imagens enviadas

- Aceita JPEG, PNG e WebP, conferidos pelo conteúdo e não pelo nome, até 10 MB cada, com até 60 megapixels em JPEG e 25 em PNG e WebP, que gastam mais memória para abrir. JPEG com mais de 30 varreduras é recusado, porque serve para ocupar o servidor. Outro arquivo, arquivo corrompido ou imagem animada volta como erro no formulário.
- O servidor sempre regrava: corrige a rotação, reduz para no máximo 2000 px no lado maior, sem aumentar imagem pequena, e salva em JPEG sem metadados. **A localização gravada pelo celular some**, porque a foto pode ter sido feita na casa do artesão. Transparência vira fundo branco. O original não é guardado.
- **Processo separado:** a imagem é aberta em outro processo, com limite de 8 segundos e de memória. Se ele passar do limite, só aquele envio falha, com erro no formulário. Cada processo do portal abre uma imagem por vez. Quem espera mais de 20 segundos pela vez recebe um aviso para tentar de novo.
- **O portal atende os outros enquanto isso:** o Gunicorn roda com 4 linhas de execução por processo.
- **Só abre a imagem se o resto do formulário estiver certo** e o total de produtos não passar de 3.
- **Temporários:** o que o Django grava durante o envio fica em `media/temporarios/`, esvaziada quando o contêiner sobe.
- **Sobras:** o comando `python manage.py apagar_arquivos_sobrando` apaga os temporários e as imagens sem linha no banco com mais de um dia, que só existem se um processo morrer no meio. Precisa ser agendado, como o do log.
- O Nginx aceita corpo de até 42 MB em `/painel/portfolio/` (quatro imagens); no resto, continua o padrão. Nesse endereço, cada visitante faz no máximo 60 pedidos por minuto, com folga de 20, e 5 ao mesmo tempo.
- **`/painel/imagens/<uuid>/`** entrega o arquivo, só por GET, a quem é dono do portfólio e a quem administra a seção de artesãos. Outros recebem 403, e `id` inexistente, 404. Responde `image/jpeg` com `X-Content-Type-Options: nosniff` e sem cache compartilhado.

### Telas

| Endereço | Uso | Quem |
| --- | --- | --- |
| `/painel/categorias/` | lista, em ordem alfabética | administra `artesaos` |
| `/painel/categorias/nova/` | cria (`nome`, `cor`, `tecnicas`) | administra `artesaos` |
| `/painel/categorias/<id>/` | altera (`nome`, `cor`, `tecnicas`) | administra `artesaos` |
| `/painel/portfolio/<id do vínculo>/` | painel do artesão; `?categoria=<slug>` escolhe o portfólio | dono do vínculo |
| `/painel/portfolio/<id do vínculo>/novo/` | cria o portfólio (`categoria`, com o slug) | dono do vínculo |
| `/painel/imagens/<uuid>/` | imagem | dono e quem administra `artesaos` |

- **"Administrador" que cria categoria** é o do portal ou o da seção de artesãos.
- **Criar o portfólio** só abre um portfólio vazio, que não aparece em lugar nenhum, e leva a `?categoria=<slug>`. Categoria repetida volta com 200 e o erro "Você já tem um portfólio nesta categoria.". A lista de escolha mostra todas as categorias.
- **Painel do artesão:** no alto, os dados pessoais (nome público e apresentação aprovados, com o link para editar), iguais em qualquer categoria. Abaixo, a escolha da categoria entre os portfólios que ele tem e o formulário do escolhido. Sem `?categoria`, abre o primeiro em ordem alfabética. Categoria em que ele não tem portfólio responde 404. Sem nenhum portfólio, convida a criar.
- **Formulário (POST no mesmo endereço, com `?categoria=`):** `descricao` (obrigatória, até 2.000), `links` (um por linha), e as imagens. Começa pelo envio pendente, ou pelo aprovado se não houver.
  - Cada imagem já existente: `imagem-<uuid>-descricao` (até 300, opcional) e `imagem-<uuid>-remover` (caixa). Se os campos dela não vierem, ela fica como está.
  - Foto do artesão: `foto-arquivo` e, se já houver uma, `foto-remover` (caixa). Arquivo novo troca a que havia, mesmo com a caixa marcada. Sem nenhum dos dois, fica como está. O formulário avisa que a foto é pública.
  - Três lugares para fotos novas de produtos: `nova-1-arquivo`, `nova-1-descricao`, até `nova-3-...`. Descrição sem arquivo é ignorada.
  - Mais de 3 fotos de produtos no total volta com erro. Se outra aba mudou o portfólio e uma imagem sumiu, volta com a mensagem para recarregar a página, sem gravar nada.
- Menu: "Categorias" para quem administra `artesaos`, "Meus portfólios" para o artesão.

### Telas do painel

Seguem as peças de `padrao-visual`, seção "Painel". O que é próprio daqui:

- **Categorias:** botão "Nova categoria" e a lista, cada uma com o nome, uma bolinha na cor dela, "Cor: <nome da cor>" e "Editar". Lista vazia: "Nenhuma categoria ainda.".
- **Meus portfólios,** nesta ordem:
  1. o quadro "Seus dados (valem para todas as categorias)", com o nome, a apresentação e o contato aprovados e o link "Editar nome, apresentação e contato";
  2. um botão por categoria em que há portfólio, com a escolhida preenchida e as outras em contorno, e "Criar portfólio em outra categoria";
  3. "Portfólio de <categoria>" e a situação: esperando aprovação, com o que foi enviado; já aprovado; ou nada aprovado ainda;
  4. o formulário: descrição, links, "Foto do artesão", um quadro para cada foto de produto que já existe, com a imagem, a descrição e a caixa de remover, o aviso dos limites e três quadros em contorno para fotos novas. O botão é "Enviar para aprovação".
- **Erro no envio:** o aviso no alto do formulário diz que nada foi enviado e que os arquivos precisam ser escolhidos de novo.
- **Novo portfólio:** a escolha da categoria e a frase de que ele começa vazio e nada aparece antes da aprovação.
- **Equipe e realizadores:** botão "Incluir" e uma lista por grupo, com a imagem em 4 rem, o nome, a ordem, "Alterar" e "Excluir". Grupo vazio: "Ninguém ainda. A página e o PDF saem sem esta parte.". Excluir abre outra tela, que avisa que não dá para desfazer.

### Log

| Ação | `acao` | `item` | `detalhe` | `secao` |
| --- | --- | --- | --- | --- |
| Criar categoria | `criou` | `Categoria <nome>` | | `artesaos` |
| Renomear, se mudou | `alterou` | `Categoria <nome novo>` | `antes: <nome antigo>` | `artesaos` |
| Criar portfólio | `criou` | `<usuário> (portfólio de <categoria>)` | | `artesaos` |
| Enviar, aprovar, recusar | como já é | `<usuário> (portfólio de <categoria>)` | campos que mudam | `artesaos` |

## Página pública e PDF

### O que é público

Um portfólio está no site quando tem `descricao`, o vínculo é de artesão, a conta está ativa e o perfil tem `nome_publico`. A regra fica em um lugar só, `catalogo.publico.publicados()`, e valem por ela as páginas, as imagens e os PDFs. Nada de `Envio` é lido ali.

### Dados do catálogo público

- **`contas.Perfil.email_publico`** (até 254, `EmailField`) e **`contas.Perfil.whatsapp`** (como `telefone`): opcionais, só no perfil de artesão, como o endereço; em um perfil de guia, o envio é recusado. Entram em `CAMPOS_ENVIO`. O formulário não preenche o e-mail com o da conta. Vazio, some.
- O aviso do formulário diz também que os dados também entram no PDF do catálogo e que quem já baixou continua com ele.
- **`Categoria.tecnicas`** (até 200, opcional): texto livre, com vírgulas, que aparece na página da categoria e na abertura dela no PDF. Vai no formulário de criar e de editar; mudar grava no log `técnicas` em `detalhe`, sem o texto.
- **`contas.Perfil.cidade`** (até 80, opcional, só no perfil de artesão): pública e com aprovação, como "Sousa - PB" no catálogo. É separada do endereço, que tem a opção de publicar.
- **`Categoria.cor`**: `terracota`, `ocre`, `verde`, `azul` ou `roxo`, escolhida ao criar e ao renomear. O formulário de categoria nova sugere a menos usada. Sem cor, ou com cor fora da lista, o formulário volta com erro. As cores em si ficam no CSS e no arquivo de estilo do PDF.
- **`Arquivo.miniatura`**: JPEG de até 640 px no lado maior, sem aumentar imagem menor, em `portfolios/`, feito no mesmo processo separado que regrava a imagem, e apagado junto com ela. Vazio nas imagens de antes: aí vale a imagem inteira.
- **`Credito`** (`grupo` `equipe` ou `realizador`, `nome` até 120, `imagem` opcional, `ordem`): quem aparece nas duas últimas páginas do PDF e no fim da página do artesanato. A imagem passa pelo mesmo `processar`, até 10 MB, e o arquivo antigo sai do disco ao trocar ou excluir. É guardada em `media/catalogo-creditos/`. No máximo 30 por grupo.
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
| `/artesanato/creditos/<id>.jpg` | a imagem de alguém da equipe ou de um realizador; sem imagem ou sem cadastro, 404 |
| `/artesanato/catalogo.pdf` | o PDF completo |
| `/artesanato/<slug>/catalogo.pdf` | o PDF da categoria |

- Categoria sem ninguém no site abre com 200 e "Nenhum artesão publicado ainda.", sem link de PDF, e não entra na lista. O PDF dela, e o completo sem nenhum artesão, respondem 404. Slug que não existe, 404.
- **Quadro do artesão:** a foto dele, nome, apresentação, descrição, links do portfólio, as fotos de produtos em miniatura e o contato (WhatsApp, telefone, e-mail, redes, cidade e `endereco_publico`). O que está vazio não deixa rótulo; sem a foto do artesão, o quadro dela mostra a pegada da categoria. WhatsApp abre `https://wa.me/55...`; e-mail, `mailto:`. Links de fora com `rel="noopener noreferrer nofollow"`. A página da categoria mostra também a pegada na cor dela e as técnicas.
- **Imagem:** pública só se o `id` está em `imagens` ou é a `foto` do portfólio aprovado, e o portfólio está no site. Senão, 404, também para o dono e para quem administra, que usam o endereço do painel. `alt` é a descrição ou, sem ela, "Trabalho de <nome>"; na foto do artesão, "Foto de <nome>".
- Os arquivos saem por `config.comum.entregar`. O Nginx tem `location` internos para `portfolios/`, `catalogo/` e `catalogo-creditos/`, sem alcançar o resto de `media/`.
- "Artesanato" está no menu público.

### Aparência das páginas

As páginas seguem o modelo aprovado em 2026-12-23, feito a partir do catálogo de referência. O que está aqui basta para refazê-las: a versão em código fica em `frontend/src/catalogo.css` e em `templates/catalogo/artesanato*.html`.

**Regras gerais**

- `/artesanato/` tem a capa, o índice (`#indice`) e, se houver alguém cadastrado, a equipe e os realizadores. `/artesanato/<slug>/` tem a abertura e uma ficha por artesão, 12 por página, com a navegação entre páginas no fim. A abertura aparece em todas as páginas da lista, com o total de artesãos.
- As folhas ocupam o espaço entre o cabeçalho e o rodapé do portal, sem margem, até 110rem de largura.
- A folha tem 1440 por 810 pontos e acompanha a largura: `--u` é um ponto, 1/1440 da largura do miolo. Os números abaixo são pontos, medidos do canto superior esquerdo da folha.
- A altura é mínima: nome, descrição ou contato longos fazem a folha crescer.

**Cores e letra**

| O quê | Valor |
| --- | --- |
| Fundo das folhas | `#eae2d1`; na capa, `#fff` |
| Texto | `#1a1a1a`; contato, técnicas e etiqueta, `#38352c`; texto suave, `#665f4d` |
| Molduras das fotos | `#ded3be`, com textura |
| Etiqueta e botão do PDF | `#e7c980`, com textura |
| Ícones do contato | `#565e4a` |
| Pegadas | terracota `#a5533a`, ocre `#d9a441`, verde `#55604a`, azul `#2f6f82`, roxo `#7a3f63` |
| Letra | JetBrains Mono, a mesma do PDF: 700 nos títulos, 500 nos nomes do índice, 400 no resto; linha de 1,22 |

**Artes,** todas decorativas, sem texto para leitor de tela, menos o logo:

- em `catalogo/static/catalogo/`: `capa.jpg` (dois dinossauros de pescoço comprido diante do sol, com morros, pedras, arbustos e pegadas, e a parte de cima branca para o título), `faixa.png` (barra vertical de grafismos em terracota, ocre e verde), `seixos.png` (seis marcas marrons), `vale-dos-dinossauros.png` (o logo) e uma `pegada-<cor>.png` de três dedos por cor;
- em `catalogo/static/catalogo/pagina/`: os morros `claro`, `ocre`, `terracota` e `areia`, a `moldura`, a `moldura-produto`, a `etiqueta`, o `fio` (linha fina, ocre, com jeito de traço à mão) e, em `icones/`, `whatsapp`, `instagram`, `rede`, `telefone`, `email` e `alfinete`.

**Capa:** a arte cobre a folha. Logo em (472, 40), com 466 de largura. Título em duas linhas, "Catálogo digital" e "Artesanato de Sousa", centralizado, em maiúsculas, com o topo em 152, letra de 64, linha de 67 e espaço de 13 entre as letras.

**Índice**

- Uma linha por categoria com artesãos, em ordem alfabética, na coluna de 675 a 1337, a partir de 40. Cada linha tem no mínimo 139,5 de altura, com o fio embaixo, menos na última.
- Na linha, a pegada na cor da categoria (118 de altura) e, 62 depois, o nome em maiúsculas, letra de 28 e espaço de 2,8, com o número de artesãos embaixo, em 16. A linha inteira é o link.
- Depois da última, alinhado aos nomes, o botão "Baixar o catálogo completo (PDF)".
- À esquerda e embaixo, nesta ordem de baixo para cima: morro claro (556 por 764, encostado à esquerda, 48 acima da base), ocre (607 por 191, a partir de 202) e terracota (581 por 405, no canto). Seixos no canto direito de cima, com 94 por 138, cortados pela borda.

**Abertura da categoria**

- Faixa de 99 de largura na borda esquerda, repetida a cada 810 quando a folha cresce. É a mesma nas fichas.
- "↑ Índice" em (125, 32), letra de 17, leva a `/artesanato/#indice`.
- Pegada em (244, 207), com 268 de altura. A coluna do texto começa em (548, 221) e termina 31 antes da borda: nome em maiúsculas, fio, técnicas (23), "N artesãos neste capítulo · Sousa · PB" (18,6, suave) e o botão "Baixar este capítulo (PDF)".
- Letra do nome: 57 até 15 caracteres, 48,5 até 30 e 40 acima disso.
- Morro areia, espelhado, no canto direito de baixo (714 por 229). Morro ocre embaixo, logo depois da faixa (526 por 166). Nas categorias de cor terracota, o ocre vai para o canto direito de cima, de cabeça para baixo (529 por 166, saindo 93 pela borda), como a abertura de Têxtil no catálogo.
- Categoria nova usa a pegada e a cor escolhidas no cadastro. Sem técnicas, a linha delas não aparece. Sem ninguém no site, "Nenhum artesão publicado ainda." entra no lugar do total e do botão.

**Ficha do artesão**

- Duas colunas: a foto, de 114 a 530, e o texto, de 556 a 1417. "↑ Índice" como na abertura.
- **Foto:** a moldura começa em 102, com 416 de largura e respiro de 27 em cima, 15 à direita e embaixo e 11 à esquerda. A foto tem 390 de largura, cantos de 28 e a altura dela, até 585. Foto deitada aparece inteira e a moldura encolhe; só a mais alta que 2 por 3 é cortada, a partir de um quarto do alto. Sem foto, a moldura inteira mostra a pegada da categoria no centro, com 45% da largura.
- **Nome** no topo da coluna do texto, a 30: letra de 46 e espaço de 6 até 24 caracteres, 36 e 3 até 33, e 28 e 1 acima disso, com quebra de linha.
- **Categoria:** a pegada (80 de altura) e a etiqueta (no mínimo 233 por 58, cantos de 12), com o nome em maiúsculas, letra de 25,6 até 15 caracteres e 17 acima disso. Depois, o fio.
- **Texto:** a apresentação, a descrição e os links do portfólio, sublinhados, em letra de 19,5 e linha de 27. Ocupa no mínimo 200 de altura.
- **Produtos:** até três molduras de 263 de largura, com 20 entre elas e foto quadrada, cortada no centro, de cantos de 14. Só aparecem as que há. O clique em qualquer foto abre a imagem inteira.
- **Contato:** depois de outro fio, até três colunas, com um traço vertical depois da primeira: WhatsApp e redes; telefone e e-mail; cidade e endereço. Coluna vazia some. Cada item tem o ícone, de 42, e o valor em letra de 17; o nome do contato ("WhatsApp:") fica só para leitor de tela. O Instagram aparece como `@conta`, com o ícone dele; as outras redes, como o endereço sem `https://` e `www.`. `catalogo.publico.contato(rotulo, valor)` dá o texto, o ícone e o link (o telefone com `tel:`), para a página e para o PDF.

**Equipe,** depois do índice, na ordem do cadastro

- "Quem desenvolveu este livro" centralizado, a 201 do alto, letra de 27,6 sem negrito, texto suave, e o fio de 823 em 270.
- A partir de 297, cinco quadros por linha, de 246 por no mínimo 319, com 26 entre eles, cantos de 18 e a moldura dos produtos. Em cada um, a foto em um círculo de 156, com borda de 4 nas cinco cores das pegadas, em ciclo, e o nome em negrito de 20. Sem foto, o círculo fica vazio.
- Embaixo, o logo do Vale dos Dinossauros, com 347 de largura, o morro areia à esquerda (468 por 150) e o ocre, espelhado, à direita (468 por 147). Seixos no canto direito de cima.

**Realizadores**

- "Realizadores" em maiúsculas, a 154 do alto, letra de 51 em negrito; "Quem acreditou e tornou este catálogo possível", em 25,6; e o fio em 291.
- Logos a partir de 380, centralizadas, com 28 entre elas: 210 de altura e até 291 de largura, sem mudar a proporção. As que não cabem na linha passam para a de baixo. O branco da imagem se mistura ao fundo (`mix-blend-mode: multiply`). O nome é o texto alternativo e aparece escrito só no lugar da logo de quem não tem imagem.

**Imagem aberta:** a faixa à esquerda, "Voltar para <categoria>", o nome do artesão e a foto inteira em uma moldura, com até 85% da altura da tela no computador e a descrição embaixo.

**Letra mínima:** 0,8125rem a 1rem conforme o texto, para nada ficar miúdo em tela estreita.

**Até 900 px de largura,** as mesmas peças ficam empilhadas:

- faixa de 2,4rem à esquerda na abertura, nas fichas e na imagem aberta; capa e índice sem faixa;
- capa com o logo e o título em cima e a arte embaixo, centrada nos dois dinossauros e cortada dos lados;
- índice com pegadas de 4,7rem e os três morros embaixo da lista;
- abertura com a pegada em cima do nome e os morros embaixo;
- equipe em dois quadros por linha, e realizadores em duas colunas de logos com 7 rem de altura;
- ficha na ordem nome, categoria, foto, texto, produtos (sempre em três colunas) e contato em uma coluna só, com uma linha entre as fichas.

### Painel de equipe e realizadores

`/painel/catalogo/` lista os dois grupos, com botões para incluir (`/painel/catalogo/novo/`), alterar (`/painel/catalogo/<id>/`) e excluir (`/painel/catalogo/<id>/excluir/`, POST depois de confirmar na tela). O Nginx aceita até 11 MB em `/painel/catalogo/`, com os limites de pedidos dos outros envios, menos na imagem, que a lista mostra várias vezes. Campos: `grupo`, `nome`, `ordem` (número de 0 a 999), `imagem` e, se já houver uma, `remover_imagem`. A imagem aparece no painel por `/painel/catalogo/<id>/imagem.jpg`. Tudo só para quem administra `artesaos`, com link "Equipe e realizadores" no menu. O formulário avisa que o nome e a imagem aparecem no site e no PDF público e que é preciso ter autorização de cada pessoa e instituição.

Log, na seção `artesaos`: `criou`, `alterou` (com os nomes dos campos em `detalhe`) e `excluiu`, com `item` "Equipe do catálogo: <nome>" ou "Realizador do catálogo: <nome>". Categoria com cor trocada: `alterou`, `Categoria <nome>`, `detalhe` "cor: <nova>"; se mais de um muda, separados por "; ", nesta ordem: "antes: <antigo>; cor: <nova>; técnicas". Ao criar, sem `detalhe`.

### O PDF

- **WeasyPrint**, que monta o PDF a partir de um template HTML e CSS do Django. A imagem Docker e a verificação no GitHub instalam a biblioteca Pango, de que ele precisa. A fonte JetBrains Mono, livre e a mesma do modelo, fica em `catalogo/fontes/` com a licença.
- **Páginas,** na proporção 16:9 do catálogo de referência: capa; índice das categorias com a pegada e o link para a página (só no completo); em cada categoria, a abertura (pegada, nome, técnicas e "N artesãos neste capítulo · Sousa · PB") e uma ficha por artesão, por nome; por fim, "Quem desenvolveu este livro" e "Realizadores", se houver alguém.
- **Ficha:** a foto do artesão à esquerda; à direita, o nome, a categoria com a pegada na cor dela, a descrição, as fotos de produtos e o contato, com ícones que têm texto alternativo. O tamanho da letra sai do comprimento da descrição, sem montar a folha duas vezes; se não couber, continua na folha seguinte; nada é cortado. Sem a foto do artesão, o quadro dela mostra a pegada da categoria. Com menos de três fotos de produtos, só aparecem as que há. As imagens entram reduzidas, para o arquivo ser leve.
- **Artes** em `catalogo/static/catalogo/`, tiradas do catálogo de referência com autorização: capa, faixa, morros, seixos, uma pegada por cor, o logo do Vale dos Dinossauros e os seis logos dos realizadores. Servem ao PDF e às páginas. Trocar o arquivo e subir `VERSAO` troca a arte.
- **Nada de fora:** o WeasyPrint só abre, por um buscador próprio, as artes, as fontes e as imagens daquele catálogo. Qualquer outro endereço é recusado, e todo texto é escapado pelo Django.

### Desenho do PDF

Medidas em pixels do CSS, em folhas de 1440 por 810, do canto superior esquerdo. A versão em código é `templates/catalogo/pdf/estilo.css`. As cores das pegadas, o texto em maiúsculas e as artes são os das páginas; o que muda está aqui.

- **Cores:** fundo `#e9e2d0` (capa em `#ffffff`), texto `#1c1a17`, molduras `#dfd3bf`, etiqueta `#e8c983`, fios `#d2ae74` de 2, texto suave `#57523f`, e `#4d5642` no título da equipe e na chamada dos realizadores. Molduras e etiquetas são lisas, sem textura, e o fio é reto.
- **Letra:** JetBrains Mono 400 e 700, latino e latino estendido; 19 no texto, linha de 1,4. Valores longos quebram a linha: nada sai da folha.
- **Capa:** a arte cobre a folha. Logo em (472, 40), 466 por 88. Título centralizado, a partir de 140, letra de 62, linha de 75 e espaço de 13.
- **Índice:** cinco categorias por folha, em linhas de 139 na coluna de 680 a 1336, a partir de 40. Pegada de 93 por 118 e, 62 depois, o nome em letra de 26 e espaço de 3,5. Fio embaixo, menos na última. Os morros viram uma imagem só, de 680 por 810, nesta ordem: claro na caixa (0, 18, 578, 810), ocre em (300, 672, 670, 810) e terracota em (0, 415, 565, 810). Seixos de 104 por 153 em (1336, -43).
- **Abertura:** a folha de apresentação da categoria, para onde o índice leva. Faixa de 99 na esquerda. "↑ Índice" em (125, 32), letra de 17, só no PDF completo. Pegada em (245, 207), 212 por 268. Texto a partir de (553, 258), com 868 de largura: nome em letra de 56 e espaço de 8, ou 40 e 4 acima de 30 caracteres; fio; técnicas em 23; total em 19, suave. Morro ocre girado em (1015, 0), 425 por 150, e morro areia espelhado em (732, 583), 708 por 227, em todas as categorias.
- **Ficha:** faixa na esquerda e margens de 30 em cima, 24 à direita, 6 embaixo e 114 à esquerda.
  - "↑ Índice" em (125, 32), letra de 17, só no PDF completo, como na abertura. Leva à primeira folha do índice.
  - Foto do artesão 73 abaixo da margem, 388 por 598, com respiro de 14 e cantos de 18 na moldura e 14 na foto, cortada a partir do alto. Sem foto, a pegada de 212 por 268 no centro.
  - Texto 460 à direita da margem. Nome em letra de 46 até 24 caracteres, 36 até 33, 30 até 80 e 24 acima. Pegada de 63 por 80 e etiqueta com o nome da categoria em 25.
  - A descrição tem três tamanhos, pelo comprimento, contando 80 a mais por quebra de linha: até 400, letra de 19,5 e linha de 27; até 850, 16 e 22; acima, 13,5 e 17, com a foto do artesão em 290 de largura e o texto a 362.
  - Produtos em molduras de 230 por 223, com respiro de 10 por 16 e 20 entre elas. A altura cai para 165 na descrição média e 126 na longa.
  - Contato em até três colunas (38%, 42% e o resto), com ícones de 28 e letra de 15. Vira lista de dois por linha se um valor passar de 30 caracteres na primeira coluna, 32 na segunda ou 40 na terceira; valor de mais de 40 ocupa a linha toda.
  - Descrição longa, nome de mais de 33 caracteres, contato em lista ou coluna com mais de dois itens apertam a ficha: ícones de 22, contato em 14 e produtos com 150 de altura.
- **Equipe:** cinco por folha. Título em 198, letra de 27 sem negrito, e fio de 824. Quadros de 246 por 318, com 26 entre eles, foto em um círculo de 148 com borda de 4 nas cinco cores, em ciclo, e o nome em negrito de 20, ou 15 acima de 45 caracteres. Logo em (548, 675), 345 por 65. Seixos, morro areia em (-60, 678) e ocre espelhado em (1070, 670).
- **Realizadores:** seis por folha. Título em 148, letra de 52, e a chamada "Quem acreditou e tornou este catálogo possível" em 24. Logos em uma linha, centradas na altura, com 28 entre elas, a partir de 400: cada uma no maior tamanho que cabe em 291 por 225, sem mudar a proporção. Se a linha passar de 1300 de largura, todas encolhem juntas. As logos entram multiplicadas pela cor do fundo, então o branco da imagem enviada some, sem quadro. O nome fica no texto alternativo e só aparece escrito, em 20, no lugar da logo de quem não tem imagem ou cujo arquivo não abre. Seixos em (1336, 40).
- **Imagens:** as fotos entram com até 1200 px no lado maior, e as de produtos e créditos, 500, em JPEG de qualidade 80. As artes entram em JPEG, já sobre a cor do lugar em que aparecem, sem transparência: o arquivo fica menor e mais rápido de montar.
- **Leitor de tela:** o PDF sai com marcação (`pdf_tags`), e toda imagem do conteúdo tem texto alternativo.

### Quando o PDF é refeito

- `catalogo.pdf.dados(categoria=None)` (sem categoria, o completo) devolve, em listas e textos simples, tudo o que o PDF mostra. O template só recebe isso. A `impressao` é o SHA-256 desses dados com `VERSAO`, que muda quando o desenho muda.
- `catalogo.pdf.atualizar()` refaz só os PDFs cuja impressão não bate, apaga os que não têm mais ninguém e troca o arquivo depois que o novo está pronto. Uma trava no banco deixa um só trabalhar por vez; quem não a consegue sai sem erro. Ao terminar, confere de novo, para pegar o que mudou no meio. A falha de um PDF vai para o log e não impede os outros; o comando termina com erro. É o que roda `python manage.py gerar_catalogos`.
- `catalogo.pdf.pedir()` chama `catalogo.pdf.iniciar_processo()`, que roda o comando em outro processo (`gerar_catalogos --espera 10`), em prioridade baixa, sem segurar o pedido, com limite de 10 minutos. É chamado depois que a transação termina, quando muda ou some um `Perfil` de artesão, um `Portfolio`, uma `Categoria`, um `Credito`, um vínculo de artesão ou a conta dele. Se nada público mudou, não inicia nada. Várias mudanças na mesma transação pedem uma vez só. O comando pega a trava e espera 10 segundos antes de ler o catálogo, para juntar aprovações seguidas em uma geração.
- **No download,** o portal compara a impressão guardada com a de agora. Se não bate, responde 503 com `Retry-After: 30`, uma página que diz que o PDF está sendo atualizado, e pede a atualização de novo, no máximo uma vez por minuto em cada processo do portal. Assim uma falha se conserta sozinha, sem agendamento.
- O arquivo baixado se chama `catalogo-artesanato.pdf` ou `catalogo-<slug>.pdf`.
- `apagar_arquivos_sobrando` também limpa `catalogo/` e `catalogo-creditos/`.

### Comandos de carga

- **`carregar_realizadores`** cadastra as seis instituições do catálogo, com os logos de `realizadores/` (a do instituto federal é a do Sertão Paraibano, Campus Sousa, e não a do catálogo de referência), só se ainda não houver nenhum realizador. São dados de verdade e podem ir ao ar. A equipe não vem no código, porque são nomes de pessoas: cadastra-se pelo painel.
- **`carregar_exemplos` e `apagar_exemplos`** estão em `dados-ficticios`: contas, senha, proteção e o que cada um apaga. Do catálogo, o primeiro cria as categorias abaixo que faltarem, com dois artesãos em cada, já aprovados, com foto e três fotos de produtos. As categorias ficam quando os exemplos são apagados.

| Categoria | Cor | Técnicas |
| --- | --- | --- |
| Têxtil | terracota | Crochê, Macramê, Bordado, Costura, Tricô |
| Escultura e Modelagem | ocre | Barro, Argila, Madeira, Biscuit |
| Reciclagem e Metais | verde | Reaproveitamento, Latas, Ferro, Arame |
| Artes Visuais | azul | Pintura, Desenho, Xilogravura, Mosaico |
| Fibras Naturais | roxo | Palha, Cipó, Sisal, Cestaria |

## Risks / Trade-offs

- Depois de uma recusa, o formulário volta ao que está aprovado, e as imagens novas precisam ser enviadas de novo.
- Enquanto um PDF é refeito, quem clica vê o aviso em vez do arquivo. É o preço de nunca entregar um dado que o artesão já retirou.
- Quem já baixou um PDF continua com ele. O formulário do perfil avisa isso.
