# Design

## Context

O guia é um `contas.Vinculo` com papel `guia` na seção `turismo`, e o `contas.Perfil` dele passa por aprovação. O sítio do Dinotour é outro cadastro, em `dinotour`.

## Goals / Non-Goals

**Goals:** locais, roteiros e guias, com cadastro pelo painel e páginas públicas, coordenadas que dá para ocultar e ligação com o passeio 360.

**Non-Goals:**

- Mapa dentro do turismo e fotos de locais e roteiros.
- Roteiro criado por quem não é guia.

## Decisions

### Dados (app `turismo`)

- **`Local`**: `nome` (até 120), `slug` (único, gerado na criação, não muda ao renomear), `tipo` (`ponto` "Ponto turístico", `restaurante` "Restaurante", `sitio` "Sítio"), `descricao` (até 3.000, opcional), `latitude` e `longitude` (decimais com 6 casas, obrigatórias), `ocultar_coordenadas` (falso por padrão), `sitio` (ligação opcional para o sítio do Dinotour, recusada também pelo banco se o tipo não for `sitio`), `versao` (número que sobe a cada mudança).
- **`Roteiro`**: `criador` (vínculo de guia; fica vazio se o papel for retirado), `slug` (único, gerado do nome enviado; acompanha o nome a cada envio até a primeira publicação, para um nome recusado não virar endereço, e depois não muda), `nome` (até 120), `descricao` (até 2.000, opcional), `pontos` (JSON). Só guarda o que foi aprovado, como o portfólio. Está publicado quando tem `nome`.
- **`pontos`**: lista de 2 a 20 itens `{"local": <id>, "km": "12.5", "fazer": "..."}`, na ordem da visita.
  - `km` é digitada: a distância por estrada desde o ponto anterior, de 0 a 999,9, com uma casa. É texto com ponto decimal. No primeiro ponto é sempre `"0.0"` e não é pedida. A página mostra também o total.
  - `fazer` é obrigatório, com até 500 caracteres.
  - O mesmo local pode aparecer mais de uma vez.
- **`GuiaDoRoteiro`** (`roteiro`, `vinculo`), único por par: quem faz o roteiro. Some com o vínculo ou com o roteiro.

### Quem pode

| Ação | Quem | Aprovação |
| --- | --- | --- |
| Cadastrar, editar e excluir local | administra `turismo` | não |
| Criar roteiro, e editar o que criou | guia | sim |
| Marcar ou desmarcar que faz um roteiro publicado | qualquer guia | não |
| Excluir roteiro | administra `turismo` | não |

- **Só administradores cadastram locais, por enquanto.** É escolha de projeto. A regra fica em uma função só, `contas.permissoes.pode_cadastrar_local(usuario)`, usada por todas as telas e pelo menu. Para liberar aos guias, muda-se essa função e o cadastro deles passa pela aprovação, como o roteiro.
- **Marcar que faz não passa por aprovação** porque nenhum texto novo aparece: só o nome público do guia, que já foi aprovado. Quem cria o roteiro começa marcado e pode desmarcar.
- **Guia no site:** aparece só com o papel de guia, nome público aprovado e conta ativa. Sem isso, a marcação fica guardada, e `/painel/roteiros/` avisa o guia de que falta o perfil, com a ligação para preenchê-lo.

- **Contato do guia:** telefone e redes do perfil aprovado (campos em `login-permissoes`, regras em `catalogo-artesaos`) aparecem na lista de guias e na página do roteiro. O telefone é uma ligação `tel:+55...`, e cada rede, uma ligação em outra aba com `rel="noopener noreferrer nofollow"`. O endereço nunca aparece nas páginas do turismo.

### Foto do guia

- **`contas.Perfil.foto`**: o `id` (texto) da `FotoDePerfil` aprovada, ou vazio. Entra em `CAMPOS_ENVIO`. Só no perfil de guia: no de artesão o campo não aparece, e um envio com foto é recusado. É opcional.
- **`contas.FotoDePerfil`** (`id` UUID, `perfil` com `related_name="fotos"`, `arquivo`, `criado_em`): um JPEG de até 640 px no lado maior, em `media/guias/`, com nome sorteado. Some do banco e do disco com o perfil.
- **Formulário** (`/painel/perfil/<id do vínculo>/`): `foto` (arquivo) e, se já houver uma, `remover_foto`. Com os dois, vale o arquivo novo. Sem nenhum, a foto continua. As regras do arquivo são as de `base-portal`, e a imagem só é aberta se o resto do formulário estiver certo.
- O envio traz `foto`: a nova, a atual ou, para remover, vazio. A atual é a do envio pendente ou, sem ele, a aprovada. Se não há foto aprovada nem nova, o campo não vai no envio, e a fila não o mostra. Um id malformado, de outro perfil ou que não existe é recusado.
- Foto que não está no perfil aprovado nem no envio pendente é apagada, do banco e do disco, ao enviar, aprovar ou recusar. Se o envio falhar, o arquivo gravado também sai.
- O dono e quem administra a seção veem a foto, aprovada ou pendente, no painel. O endereço público só entrega a aprovada de um guia que está no site; as outras respondem 404.

### Coordenadas

- No formulário, um campo só, `coordenadas`, no formato que o Google Maps copia: `-6.759123, -38.231456`. Latitude de -90 a 90 e longitude de -180 a 180, arredondadas para 6 casas. O espaço depois da vírgula é opcional. Outro formato volta com erro que mostra um exemplo.
- A página do local mostra as coordenadas e o botão "Abrir rota no Google Maps", ligação para `https://www.google.com/maps/dir/?api=1&destination=<lat>,<long>`, em outra aba, com `rel="noopener noreferrer"`.
- **Ocultas:** quem não administra `turismo` não recebe as coordenadas em nenhuma resposta: nem na página do local, nem no roteiro, na lista, no formulário do roteiro ou na fila. O registro guarda só o nome do campo, nunca o valor. Vale no pedido seguinte à mudança: as páginas do turismo saem com `Cache-Control: no-cache`.
- **Aba antiga não desfaz a opção de ocultar:** o formulário leva a `versao` lida em um campo escondido. Se outra pessoa mudou o local nesse meio-tempo, volta com o aviso para recarregar a página e nada é gravado.
- **Ligação com o Dinotour:** o local e o sítio são o mesmo lugar. Ocultar em um dos dois esconde nos dois e em qualquer outro local ligado ao mesmo sítio. A regra fica em `dinotour/coordenadas.py`, usada pelas duas áreas. Se o local está com a opção desligada mas o sítio o esconde, o formulário avisa. Excluir um dos dois, ou desfazer a ligação, não revela nada: a opção é ligada no cadastro que fica, e a tela avisa.
- O formulário do local avisa que nome e descrição são públicos mesmo com a opção ligada.

### Aprovação do roteiro

- Usa `aprovacao.servicos.enviar`, com `CAMPOS_ENVIO = ("nome", "descricao", "pontos")` e os pontos de extensão que o portfólio já usa.
- Criar grava o `Roteiro` vazio, a marcação de quem criou e o envio na mesma transação. O roteiro não aparece no site até ser aprovado. Se for recusado, continua na lista do guia, que pode corrigir e enviar de novo.
- `conferir_envio` confere o conjunto e trava os locais citados, na ordem de `pk`. Local que não existe mais volta com erro.
- **Tirar o papel de guia:** trava os roteiros dele na ordem de `pk`, recusa os pendentes e apaga os que nunca foram publicados. Os publicados ficam no ar, sem criador, porque outros guias podem fazê-los. Roteiro sem criador não aceita envio.
- **Excluir roteiro** recusa o envio pendente, com registro, e apaga. Vale também para o que nunca foi publicado.
- **Excluir local** trava o local e só apaga se nenhum roteiro, no ar ou em envio pendente, o usar. Se usar, volta com a mensagem e os nomes dos roteiros publicados.
- Na fila, os pontos aparecem numerados, com nome do local, quilometragem e o que fazer.

### Telas

| Endereço | Uso | Quem |
| --- | --- | --- |
| `/turismo/` | locais, em ordem alfabética, 24 por página, com filtro `?tipo=` | todos |
| `/turismo/locais/<slug>/` | página do local | todos |
| `/turismo/roteiros/` | roteiros publicados, 24 por página | todos |
| `/turismo/roteiros/<slug>/` | pontos na ordem, quilometragem, total, o que fazer e guias | todos |
| `/turismo/guias/` | guias com perfil aprovado, a apresentação e os roteiros que fazem, 24 por página | todos |
| `/turismo/guias/fotos/<uuid>.jpg` | a foto aprovada de um guia que está no site | todos |
| `/painel/perfil/fotos/<uuid>.jpg` | a foto, aprovada ou pendente, só GET | o próprio guia e quem administra `turismo` |
| `/painel/locais/` | lista para administrar, com excluir | `pode_cadastrar_local` |
| `/painel/locais/novo/` e `/painel/locais/<id>/` | formulário (`nome`, `tipo`, `descricao`, `coordenadas`, `ocultar_coordenadas`, `sitio`) | `pode_cadastrar_local` |
| `/painel/locais/<id>/excluir/` | exclusão, só por POST | `pode_cadastrar_local` |
| `/painel/roteiros/` | para o guia, os seus, com a situação, e os publicados para marcar; para quem administra, todos, com a situação e excluir | guia ou administra `turismo` |
| `/painel/roteiros/novo/` e `/painel/roteiros/<id>/` | formulário | guia; na edição, só o criador |
| `/painel/roteiros/<id>/guia/` | marcar (`faz=1`) ou desmarcar (`faz=0`), só por POST, só roteiro publicado | guia |
| `/painel/roteiros/<id>/excluir/` | exclusão, só por POST | administra `turismo` |

- As telas públicas só aceitam GET e HEAD. Roteiro não publicado responde 404. `?tipo=` desconhecido mostra todos.
- **Formulário do roteiro:** `nome`, `descricao` e as linhas `ponto-<n>-local` (id), `ponto-<n>-km` e `ponto-<n>-fazer`, com `n` a partir de 1. A quilometragem aceita vírgula ou ponto. Começa pelo envio pendente, ou pelo aprovado se não houver. Se nunca foi publicado, começa pelo último recusado, para o guia corrigir sem digitar tudo de novo. Um roteiro novo abre com duas linhas.
- **Mudar as linhas funciona sem JavaScript:** botões de envio com nome `acao` e valor `adicionar`, `subir-<n>`, `descer-<n>` ou `remover-<n>` devolvem o formulário com a mudança e tudo o que foi digitado, sem gravar nem mostrar erros. Outro valor, ou nenhum, envia para aprovação. Apertar Enter em um campo envia, e nunca muda as linhas. Ao mudar a ordem, a quilometragem fica com o ponto, e o formulário lembra de conferi-la. A da primeira linha vai em um campo escondido, para não se perder se a linha descer, e é ignorada no envio. Com 20 linhas, `adicionar` não muda nada e avisa. `remover` nunca deixa o formulário sem linha.
- O envio com mais de 25 linhas é recusado inteiro.
- Linha toda vazia é ignorada. Linha pela metade volta com o erro no campo.
- Menu do painel: "Locais" e "Roteiros" para quem pode. Menu público e página inicial: "Turismo".

### Log

Na seção `turismo`:

| Ação | `acao` | `item` | `detalhe` |
| --- | --- | --- | --- |
| Criar, editar (se mudou) e excluir local | `criou`, `alterou`, `excluiu` | `Local <nome novo>` | na edição, os nomes dos campos; a opção de ocultar com o valor: `ocultar coordenadas: sim` |
| Criar roteiro | só o `enviou` | `<usuário> (roteiro <nome>)` | |
| Enviar, aprovar, recusar | como já é | `<usuário> (roteiro <nome>)` | campos que mudam |
| Excluir roteiro | `excluiu` | `Roteiro <nome>` | |
| Marcar ou desmarcar, se mudou | `alterou` | `Roteiro <nome>` | `passou a fazer` ou `deixou de fazer` |

`<nome>` do roteiro é o aprovado ou, antes da primeira aprovação, o `slug`.

## Layout das telas

As páginas públicas têm, no alto, as abas "Locais", "Roteiros" e "Guias".

- **Locais:** "Locais para visitar" e a frase "Sítios, pontos turísticos e restaurantes de Sousa e da região." Filtro com "Todos" e os três tipos. Grade de cartões com a ilustração do tipo (sítio: pegadas; restaurante: estratos; ponto turístico: caatinga), o tipo em um selo e o nome.
- **Local:** o tipo em um selo, abaixo do título. Descrição, botão "Passeio 360" se houver sítio ligado, e "Como chegar", com as coordenadas e o botão "Abrir rota no Google Maps". Com as coordenadas ocultas, essa parte some inteira, sem aviso.
- **Roteiros:** cartões com o ícone de rota, o nome, os primeiros 160 caracteres da descrição e "N pontos, X km no total".
- **Roteiro:** descrição; "Pontos, na ordem da visita", em lista numerada ligada por uma linha tracejada, cada um com o nome do local, "Ponto de partida" ou "X km desde o ponto anterior" e o que fazer; "Total por estrada: X km"; e "Guias que fazem este roteiro", em cartões com a foto e o contato.
- **Foto do guia:** quadrada, de 10rem, cortada pelo alto, em cima do nome, com o texto alternativo "Foto de <nome público>". Sem foto, o cartão começa pelo nome.
- **Guias:** cartões com foto, nome, apresentação, contato e "Roteiros que faz".
- **Painel, locais:** como o painel dos modelos 3D, com o tipo e "coordenadas ocultas" quando for o caso.
- **Painel, roteiros:** o guia vê "Roteiros que você criou", com a situação, e "Roteiros publicados: quais você faz?", com "Eu faço" ou "Deixar de fazer". Quem administra vê "Todos os roteiros", com excluir. Situações: "Não publicado", "Esperando aprovação", "Recusado, ainda não publicado", "Publicado", "Publicado, com mudança esperando aprovação" e "Publicado. A última mudança foi recusada".
- **Formulário do roteiro:** nome, descrição e um quadro por ponto, com local, quilômetros, o que fazer e os botões "Subir", "Descer" e "Remover". No fim, "Adicionar ponto" e "Enviar para aprovação".

## Risks / Trade-offs

- O telefone publicado pode ser copiado por robôs. Tirar o telefone do site passa pela aprovação, como qualquer mudança do perfil.
- Tirar a foto do site também passa pela aprovação. O portal não confere se a pessoa da foto é o guia: quem aprova confere.
- A quilometragem é digitada e pode estar errada. Quem aprova confere.
- As coordenadas ocultas continuam no banco e nas cópias de segurança. Quem já as viu enquanto eram públicas continua com elas.
