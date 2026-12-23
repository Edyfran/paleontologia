# Design

## Context

Login, papéis, aprovação e log já existem. `contas.Perfil` guarda os dados do artesão (nome público e apresentação). O portal ainda não recebe arquivos.

Esta mudança sai em duas issues: o cadastro e o painel (#5), descritos aqui, e a página pública e o PDF (#6), que esperam o PDF do catálogo.

## Goals / Non-Goals

**Goals:** categorias, portfólios e imagens cadastrados pelo painel, com aprovação e log.

**Non-Goals:** página pública, PDF e qualquer endereço público de imagem (#6). Excluir categoria ou portfólio não foi pedido.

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
- Os arquivos passam pelo Django. Para a página pública (#6), convém o Nginx entregar as aprovadas.
