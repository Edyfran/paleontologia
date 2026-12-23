# Design

## Context

Login, papéis, aprovação, log e a parte pública já existem. O guia é um `contas.Vinculo` com papel `guia` na seção `turismo`, e o `contas.Perfil` dele (nome público e apresentação) já passa por aprovação. Esta mudança cobre as issues #7 e #11.

## Goals / Non-Goals

**Goals:** locais, roteiros e guias, com cadastro pelo painel e páginas públicas, e coordenadas que dá para ocultar.

**Non-Goals:**

- Link para o Dinotour: entra com `add-dinotour` (#10), porque os sítios de lá ainda não existem. Os cenários "Com link" e "Sem link" são testados lá.
- Mapa dentro do portal e fotos de locais e roteiros.
- Roteiro criado por quem não é guia.

## Decisions

### Dados (app `turismo`)

- **`Local`**: `nome` (até 120), `slug` (único, gerado na criação, não muda ao renomear), `tipo` (`ponto` "Ponto turístico", `restaurante` "Restaurante", `sitio` "Sítio"), `descricao` (até 3.000, opcional), `latitude` e `longitude` (decimais com 6 casas, obrigatórias), `ocultar_coordenadas` (falso por padrão), `versao` (número que sobe a cada mudança).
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

- **Contato do guia:** telefone e redes do perfil aprovado (campos em `add-catalogo-artesaos`) aparecem na lista de guias e na página do roteiro. O telefone é uma ligação `tel:+55...`, e cada rede, uma ligação em outra aba com `rel="noopener noreferrer nofollow"`. O endereço nunca aparece nas páginas do turismo.

### Coordenadas

- No formulário, um campo só, `coordenadas`, no formato que o Google Maps copia: `-6.759123, -38.231456`. Latitude de -90 a 90 e longitude de -180 a 180, arredondadas para 6 casas. O espaço depois da vírgula é opcional. Outro formato volta com erro que mostra um exemplo.
- A página do local mostra as coordenadas e o botão "Abrir rota no Google Maps", ligação para `https://www.google.com/maps/dir/?api=1&destination=<lat>,<long>`, em outra aba, com `rel="noopener noreferrer"`.
- **Ocultas:** quem não administra `turismo` não recebe as coordenadas em nenhuma resposta: nem na página do local, nem no roteiro, na lista, no formulário do roteiro ou na fila. O registro guarda só o nome do campo, nunca o valor. Vale no pedido seguinte à mudança: as páginas do turismo saem com `Cache-Control: no-cache`.
- **Aba antiga não desfaz a opção de ocultar:** o formulário leva a `versao` lida em um campo escondido. Se outra pessoa mudou o local nesse meio-tempo, volta com o aviso para recarregar a página e nada é gravado.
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
| `/painel/locais/` | lista para administrar, com excluir | `pode_cadastrar_local` |
| `/painel/locais/novo/` e `/painel/locais/<id>/` | formulário (`nome`, `tipo`, `descricao`, `coordenadas`, `ocultar_coordenadas`) | `pode_cadastrar_local` |
| `/painel/locais/<id>/excluir/` | exclusão, só por POST | `pode_cadastrar_local` |
| `/painel/roteiros/` | para o guia, os seus, com a situação, e os publicados para marcar; para quem administra, todos, com a situação e excluir | guia ou administra `turismo` |
| `/painel/roteiros/novo/` e `/painel/roteiros/<id>/` | formulário | guia; na edição, só o criador |
| `/painel/roteiros/<id>/guia/` | marcar (`faz=1`) ou desmarcar (`faz=0`), só por POST, só roteiro publicado | guia |
| `/painel/roteiros/<id>/excluir/` | exclusão, só por POST | administra `turismo` |

- As telas públicas só aceitam GET e HEAD. Roteiro não publicado responde 404. `?tipo=` desconhecido mostra todos.
- **Formulário do roteiro:** `nome`, `descricao` e as linhas `ponto-<n>-local` (id), `ponto-<n>-km` e `ponto-<n>-fazer`, com `n` a partir de 1. A quilometragem aceita vírgula ou ponto. Começa pelo envio pendente, ou pelo aprovado se não houver. Se nunca foi publicado, começa pelo último recusado, para o guia corrigir sem digitar tudo de novo. Um roteiro novo abre com duas linhas.
- **Mudar as linhas funciona sem JavaScript:** botões de envio com nome `acao` e valor `adicionar`, `subir-<n>`, `descer-<n>` ou `remover-<n>` devolvem o formulário com a mudança e tudo o que foi digitado, sem gravar nem mostrar erros. Outro valor, ou nenhum, envia para aprovação. Apertar Enter em um campo envia, e nunca muda as linhas. Ao mudar a ordem, a quilometragem fica com o ponto, e o formulário lembra de conferi-la. A da primeira linha vai em um campo escondido, para não se perder se a linha descer, e é ignorada no envio. Com 20 linhas, `adicionar` não muda nada e avisa. `remover` nunca deixa o formulário sem linha.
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

## Risks / Trade-offs

- O telefone publicado pode ser copiado por robôs. Tirar o telefone do site passa pela aprovação, como qualquer mudança do perfil.
- A quilometragem é digitada e pode estar errada. Quem aprova confere.
- As coordenadas ocultas continuam no banco e nas cópias de segurança. Quem já as viu enquanto eram públicas continua com elas.
