# Design

## Context

`contas.permissoes.pode_publicar(usuario, slug)` diz quem publica em cada seção, e `pode_editar_infografico(usuario)` diz quem altera os números. O envio de imagens e a entrega pelo Nginx são os mesmos das outras áreas (`base-portal`).

## Goals / Non-Goals

**Goals:** ações por área, fotos com borrão de rostos e infográfico do reflorestamento.

**Non-Goals:** página que misture áreas, borrão em fotos de artesãos e guias, vídeo e comentários. Reconhecer quem é a pessoa: o portal só procura onde há um rosto.

## Decisions

### Dados (app `acoes`)

- **`Acao`**: `secao` (ligação para `contas.Secao`), `titulo` (até 150), `slug` (único, gerado na criação, não muda), `relato` (até 10.000), `local` (texto, até 200), `data` (do que foi feito, não pode ser futura), `publicada` (falso até publicar), `criado_em`. Todos os textos são obrigatórios. A seção não muda depois de criada.
- **`Foto`** (`id` UUID): `acao`, `arquivo`, `descricao` (texto alternativo, até 300), `pronta` (falso até ser confirmada), `rostos` (JSON com as regiões achadas, esvaziado quando a foto fica pronta), `criado_em`, `confirmada_por` e `confirmada_em`. Até 20 por ação, na ordem de envio.
- **`Numero`** do infográfico: `valor` (texto, até 20, como "12 mil"), `rotulo` (até 80), `ordem`. Até 8.
- **Áreas com ações:** `acoes.areas.AREAS = ("reflorestamento", "educacao")`, uma lista só no código. Outra área entra acrescentando a seção e um item nela.

### Da foto enviada à foto publicada

1. A imagem passa por `catalogo.imagens.processar`: conferida, reduzida para até 2000 px e sem metadados. O arquivo que veio do aparelho não é guardado.
2. Em um processo separado, com limite de 15 segundos e 2 GB de memória, um por vez em cada processo do portal, e sem as variáveis de ambiente do portal, `acoes.rostos.procurar(jpeg)` devolve os rostos.
3. A versão sem borrão fica em `media/acoes-rascunho/`, que o Nginx não alcança. Só quem pode publicar na seção a vê, pelo Django, com `Cache-Control: no-store`.
4. Depois do envio, **a tela de borrar abre**, na primeira foto ainda não confirmada. Abre também quando nenhum rosto foi achado, porque a detecção pode falhar.
5. **Confirmação em cada foto:** a pessoa escolhe o que borrar, escreve a descrição e marca "Confirmo que nenhum rosto de criança aparece nesta foto". Sem a marcação, nada é gravado, com ou sem rosto achado. Um rosto achado pode ir ao ar sem borrão, desde que ela confirme. A foto guarda quem confirmou e quando.
6. O servidor aplica o borrão, grava a foto final em `media/acoes/` com nome novo e apaga a versão sem borrão quando a transação termina. Se a gravação falhar, o arquivo novo é apagado.
7. **Foto não confirmada nunca aparece no site.** Depois de 24 horas, ela é apagada, linha e arquivo. Isso acontece ao abrir `/painel/acoes/`, ao enviar fotos e no comando `apagar_arquivos_sobrando`, que cuida também dos arquivos sem linha nas duas pastas. Um arquivo sem linha em `media/acoes-rascunho/`, que só sobra depois de uma falha, é apagado com uma hora nesses mesmos três momentos. Se o envio falhar, os arquivos dele são apagados mesmo sem resposta do banco.

A mesma tela serve para mudar a descrição ou borrar mais uma foto já pronta, com nova confirmação. O borrão é sempre somado ao que já está gravado: nenhum pode ser desfeito. Para isso, a pessoa envia a foto outra vez.

### Detecção

- **YuNet** pelo OpenCV (`opencv-python-headless==5.1.0.95`). O modelo (`face_detection_yunet_2023mar.onnx`, 230 KB, licença MIT) fica em `acoes/modelo/`, com a licença ao lado. Nada é enviado a outro serviço.
- Medido em 2026-12-23: cerca de 0,1 s por foto de 2000 px e 325 MB de memória. Achou rostos a partir de 10 px de largura e com a cabeça inclinada até 180 graus. Foi uma foto só, de um adulto de frente: **perfil, rosto coberto e grupo de crianças ainda não foram medidos**. Achou também um rosto desenhado, o que dispensa foto real nos testes.
- A foto é examinada duas vezes, no tamanho cheio e com 640 px no lado maior, e os achados repetidos são juntados. Assim aparecem os rostos pequenos do fundo e os que ocupam a foto quase toda.
- Limiar baixo (0,3): é melhor marcar um rosto que não existe do que deixar passar um. Até 100 rostos por foto.
- Cada rosto é `[x, y, largura, altura]`, em frações da imagem, de 0 a 1.
- Se a detecção falhar, a foto não é aceita, e o aviso pede para tentar de novo. Nunca segue como se não houvesse rosto.

### Borrão

- `acoes.borrao.aplicar(jpeg, rostos, tracos)` devolve o JPEG borrado, sem metadados. Cada região é reduzida a no máximo 4 blocos no lado maior, ampliada e suavizada, e o JPEG sai com qualidade 85. Um borrão leve poderia ser revertido por programa.
- **Rosto:** uma elipse centrada nele, com 1,5 vez a largura e a altura, que cobre o retângulo inteiro.
- **Traço do pincel:** `{"pontos": [[x, y], ...], "raio": r}`, com `x` e `y` em frações da largura e da altura, e `r` em fração do lado maior, de 0,005 a 0,25. Até 100 traços, 500 pontos em cada e 5.000 no total. Um ponto só vale como um círculo.
- **Traços que se tocam, ou quase, são uma região só**, borrada uma vez, com os blocos medidos pela região inteira. Borrados um a um, muitos toques pequenos deixariam um rosto grande reconhecível. Nos traços, o bloco tem pelo menos 8% do lado maior da foto, para cobrir também quem borra o mesmo rosto aos poucos, em várias confirmações.
- A imagem nunca volta do navegador: ele manda só as escolhas.

### Telas

| Endereço | Uso | Quem |
| --- | --- | --- |
| `/acoes/` | só as áreas, sem nenhuma ação | todos |
| `/acoes/<seção>/` | as ações da área, da data mais nova para a mais antiga, 12 por página (`?page=`); no reflorestamento, o infográfico em cima | todos |
| `/acoes/<seção>/<slug>/` | a ação, com fotos, relato, local e data | todos |
| `/acoes/fotos/<uuid>.jpg` | foto pronta de ação publicada; para as outras, 404 | todos |
| `/painel/acoes/` | ações das áreas em que a pessoa publica, 24 por página | `pode_publicar` em alguma área |
| `/painel/acoes/nova/` | cria (`secao`, com o slug, `titulo`, `data`, `local`, `relato`), ainda fora do site | `pode_publicar` na seção escolhida |
| `/painel/acoes/<id>/` | edita o texto e mostra as fotos | `pode_publicar` na seção da ação |
| `/painel/acoes/<id>/fotos/` | recebe até 3 fotos (`fotos`, vários arquivos), só por POST | idem |
| `/painel/acoes/<id>/publicar/`, `.../retirar/`, `.../excluir/` | só por POST | idem |
| `/painel/acoes/fotos/<uuid>/` | tela de borrar | idem |
| `/painel/acoes/fotos/<uuid>/imagem.jpg` | a foto, confirmada ou não | idem |
| `/painel/acoes/fotos/<uuid>/excluir/` | só por POST | idem |
| `/painel/infografico/` | os números | `pode_editar_infografico` |

- As telas públicas só aceitam GET e HEAD. Seção que não é área, ação de outra seção no endereço e ação não publicada respondem 404.
- **O envio de fotos entra inteiro ou não entra:** mais de 3 arquivos, mais de 20 na ação ou um arquivo recusado devolvem a tela com o aviso, que diz qual arquivo, e nenhuma foto é gravada.
- **Publicar** é direto, sem fila. Com foto ainda não confirmada, volta com o aviso e não publica. Fotos são opcionais. **Retirar** tira do ar sem apagar. **Excluir** apaga a ação, as fotos e os arquivos. Editar o texto de uma ação publicada vale na hora. Foto nova em ação publicada entra no site quando é confirmada.
- **Foto pública:** o Nginx entrega, como nos modelos 3D (`X-Accel-Redirect` para `/_enviados/acoes/`, endereço interno que só alcança `media/acoes/`), com `nosniff` e `Cache-Control: no-cache`, para a foto retirada sair do ar logo.
- **Nginx:** `/painel/acoes/` aceita corpo de até 32 MB, com os mesmos limites do portfólio.
- **Formulário da tela de borrar:** `rosto-<n>` (caixa, `n` a partir de 1, na ordem de `rostos`), `tracos` (JSON), `descricao` (obrigatória) e `sem_crianca` (caixa). **Todos os rostos começam marcados para borrar.** Se o formulário voltar com erro, nada se perde.
- **Sem JavaScript**, os rostos aparecem numerados sobre a foto, com uma caixa para cada um. **Com JavaScript**, dá para tocar no rosto para marcar ou desmarcar, e o pincel funciona com mouse e dedo, com tamanho ajustável e "Desfazer". Pelo teclado, as setas movem um círculo sobre a foto (com Shift, mais longe), Enter ou espaço o aplica, `+` e `-` mudam o tamanho, e Backspace ou Ctrl+Z desfaz. O tamanho vai de 5 a 120 milésimos do lado maior e começa em 40. A tela mostra onde vai borrar antes de confirmar. O arquivo é `js/borrao.js`, carregado só nela.
- **Infográfico:** `/painel/infografico/` tem oito linhas, `numero-<n>-valor` e `numero-<n>-rotulo`. Linha vazia é ignorada, e pela metade volta com erro. Sem nenhum número, a seção do infográfico não aparece no site.
- Menu do painel: "Ações" e "Infográfico" para quem pode. Menu público e página inicial: "Ações".

### Log

Na seção da ação (o infográfico, em `reflorestamento`):

| Ação | `acao` | `item` | `detalhe` |
| --- | --- | --- | --- |
| Criar, editar (se mudou), excluir | `criou`, `alterou`, `excluiu` | `Ação <título>` | na edição, os nomes dos campos |
| Publicar e retirar, se mudou | `publicou`, `alterou` | `Ação <título>` | ao retirar, `retirada do site` |
| Enviar fotos | `alterou` | `Ação <título>` | `fotos enviadas: 3` |
| Confirmar foto | `alterou` | `Ação <título>` | `foto confirmada sem rosto de criança; rostos achados: 3, borrados: 2, traços: 1` |
| Excluir foto | `alterou` | `Ação <título>` | `foto excluída` |
| Números, se mudaram | `alterou` | `Números do infográfico` | rótulos dos que mudaram, entraram ou saíram, como `mudas plantadas; escolas`; `ordem`, se só a ordem mudou |

## Layout das telas

- **Ações (`/acoes/`):** "Ações do projeto", "Escolha uma área para ver o que ela já fez." e um cartão largo por área, com ilustração (reflorestamento: caatinga; educação: escola; outra: pegadas) e "Veja o que esta área já fez."
- **Área:** no reflorestamento, "Em números", com quadros escuros de valor grande em ocre e o rótulo embaixo, dois por linha no celular e quatro nas telas maiores. Depois, "Ações realizadas", em cartões com a primeira foto pronta (ou a ilustração da área), título, os primeiros 160 caracteres do relato, data e local.
- **Ação:** data e local abaixo do título, relato e as fotos em grade. Tocar em uma foto abre o arquivo.
- **Painel, lista:** "Nova ação" e um item por ação, com área, data, quantidade de fotos, "No site" ou "Fora do site" e "N por conferir".
- **Painel, ação:** em cima, a situação e "Publicar" ou "Ver a página" e "Retirar do site". Depois, "Fotos (N de 20)", com "Conferir agora" se faltar alguma, a grade de fotos e o envio. Por último, o texto e "Excluir a ação".
- **Tela de borrar:** quantos rostos foram achados e o aviso de que a detecção erra; os modos "Tocar nos rostos" e "Pintar com o pincel", o tamanho e "Desfazer"; a foto, com um contorno numerado em cada rosto; as caixas "Rosto 1", "Rosto 2"…; a descrição; a confirmação; e "Confirmar foto". Depois de confirmar, abre a próxima foto por conferir.
- **Infográfico:** oito linhas de valor e rótulo.

## Risks / Trade-offs

- A detecção erra. O que protege a criança é a pessoa que confere cada foto.
- O OpenCV aumenta a imagem do Docker em cerca de 170 MB.
- Quem publica na seção vê a foto sem borrão até confirmar. Uma cópia de segurança feita nesse intervalo pode guardá-la: `media/acoes-rascunho/` precisa ficar fora das cópias.
