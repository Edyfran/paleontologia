# Design

## Context

Login, log, envio de imagens (`catalogo.imagens.processar`), entrega de arquivos pelo Nginx (`config.comum.entregar`), slug livre (`config.comum.gravar_com_slug`) e a seção `dinotour` já existem. O `turismo.Local` já tem coordenadas que dá para ocultar, e o sítio segue as mesmas regras.

**Origem do código:** o mapa, o cartão, o marcador por situação, o cadastro em uma tela e a tabela partem de https://github.com/IntegraMaker/dinotour, commit `924e4b9`, que não tem arquivo de licença. A origem fica escrita em `frontend/src/mapa.js` e em `docs/desenvolvimento.md`. O visualizador A-Frame deu lugar ao do portal. Não vieram a senha padrão, a `SECRET_KEY` fixa, a exclusão por GET, o banco versionado, os links do YouTube, a página de modelos 3D nem a busca e os menus que não funcionavam.

## Goals / Non-Goals

**Goals:** mapa como tela inicial, sítios com vídeos 360, fotos 360 e fotos normais, envio de vídeo grande que sobrevive a uma queda de conexão, conferência da metadata 360, visão que gira dentro do portal, realidade virtual nas fotos, importação do Dinotour original e ligação do local do turismo com o sítio.

**Non-Goals:**

- Converter vídeo, tirar quadro de vídeo ou reescrever o arquivo.
- Vídeos em óculos de realidade virtual (issue #33) e girar movendo o celular.
- Redirecionar o endereço do Dinotour antigo.
- Vídeo ou foto em 3D (estereoscópico) ou que não cubra a esfera inteira.

## Decisions

### Quem pode

`contas.permissoes.pode_administrar_dinotour(usuario)`: quem administra a seção `dinotour`, o que inclui o administrador do portal. Publicação direta, sem aprovação.

### Dados (app `dinotour`)

- **`Sitio`**: `nome` (até 120), `slug` (único, gerado na criação, não muda ao renomear), `descricao` (até 5.000, opcional), `latitude`, `longitude`, `ocultar_coordenadas` (falso por padrão) e `versao`, iguais aos do `Local`.
- **`Midia`**: `id` UUID, `sitio`, `tipo` (`video360`, `foto360`, `foto`), `titulo` (até 120, obrigatório, porque é também o texto para quem não enxerga), `arquivo` (só nas fotos), `largura`, `altura`, `criado_em`. Aparecem na ordem de envio. Até 40 por sítio.
- **`Versao`** (de um vídeo): `id` UUID, `midia`, `classe`, `arquivo`, `largura`, `altura`, `codec`, `bytes`, `duracao` (segundos), `tem_local`. Única por mídia e classe.
- **`Envio`** (vídeo em andamento): `id` UUID, `midia` (um por mídia), `quem`, `tamanho`, `marca`, `recebido`, `criado_em`, `atualizado_em`.
- `turismo.Local` ganha `sitio` (opcional; fica vazio se o sítio for excluído). **Só o local do tipo `sitio` pode ter essa ligação**, decisão do usuário em 2026-12-23: o formulário recusa a ligação em outro tipo, também ao mudar o tipo de um local já ligado, e o banco tem a mesma regra. Um sítio pode ter mais de um local.

### Versões de um vídeo

**Decidido pelo usuário em 2026-12-23:** além do 8K, cada vídeo aceita uma versão 4K e uma leve, opcionais. A classe não é escolhida por quem envia. O servidor a tira da largura:

| `classe` | Nome na tela | Largura |
| --- | --- | --- |
| `8k` | 8K | 7000 px ou mais |
| `4k` | 4K | de 3000 a 6999 px |
| `leve` | Leve | menos de 3000 px |

- Um vídeo aparece no site quando tem pelo menos uma versão pronta, seja qual for. Enviar uma classe que já existe é recusado, com o aviso para excluir a anterior.
- O painel mostra quais classes faltam e lembra que, só com 8K, parte dos aparelhos não toca o vídeo.

### Vídeo aceito

`dinotour.mp4.conferir(caminho)` lê só a estrutura do arquivo, em Python, sem abrir a imagem. Devolve `largura`, `altura`, `codec`, `duracao` e `tem_local`, ou levanta `ValidationError` com o motivo.

- **MP4** com índice (`moov`) e dados (`mdat`), exatamente uma faixa de vídeo, em H.264 (`avc1`, `avc3`), H.265 (`hvc1`, `hev1`), VP9 (`vp09`) ou AV1 (`av01`). Largura de até 8192 px. Arquivo cortado, com caixa de tamanho impossível ou com bytes soltos no fim é recusado.
- **Metadata 360 na faixa de vídeo**, em um dos dois formatos do Google:
  - V2: caixa `sv3d` na descrição da faixa, com `proj` contendo `equi`, sem corte (os quatro limites iguais a 0). Cubo (`cbmp`) e malha (`mshp`) são recusados.
  - V1: caixa `uuid` `ffcc8263-f855-4a93-8814-587a02521fdd` dentro de `trak`, com `Spherical` igual a `true` e `ProjectionType` igual a `equirectangular`. O XML é lido por texto, sem abrir entidades.
- **3D recusado:** `st3d` diferente de 0, ou `StereoMode` do V1 diferente de `mono`.
- **`tem_local`, verdadeiro na dúvida:** a versão continua aceita, e só sai do ar se as coordenadas do sítio estiverem escondidas. Fora do `mdat`, que não é lido, é verdadeiro se houver:
  - faixa que não seja de imagem, som ou tempo (`vide`, `soun`, `tmcd`), porque câmeras gravam o GPS em legendas e em faixas próprias;
  - marca de localização, em qualquer caixa de letras e também em UTF-16: `©xyz`, `loci`, `quicktime.location`, `gpslat`, `gpslon`, `latitude`, `longitude`;
  - par de coordenadas escrito em texto, como `-06.7591-038.2314` ou `-6.7591, -38.2314`;
  - caixa que o portal não conhece no começo do arquivo, em `udta` ou `uuid`.
- **Limites da leitura:** `moov` de até 64 MB, até 10 níveis e 10.000 caixas. Nada é lido inteiro para a memória além do `moov`. O que não for `mdat` soma no máximo 64 MB.
- O arquivo publicado é, byte a byte, o enviado.

### Envio do vídeo, em partes

Um vídeo 8K de 2 minutos tem mais de 1 GB. Em um pedido só, qualquer queda perderia tudo. Por isso o navegador o manda em partes de 8 MB (`js/envio.js`), e o envio de vídeo exige JavaScript, o que a tela avisa. O resto do cadastro funciona sem.

1. `POST /painel/dinotour/midias/<uuid>/envio/` com `tamanho` (bytes) e `marca` (até 100 caracteres, opcional; o navegador manda a data de modificação do arquivo) começa, ou retoma: se já há um envio desta mídia, da mesma pessoa, do mesmo tamanho e com a mesma marca, continua de onde parou; se for diferente, o antigo é apagado e começa outro. Se for de outra pessoa e tiver começado ou recebido algo nos últimos 10 minutos, responde 409.
2. `POST /painel/dinotour/envios/<uuid>/?inicio=<n>`, com a parte no corpo (`application/octet-stream`, até 8 MB). `inicio` precisa ser igual ao `recebido`, senão responde 409 com o `recebido` certo, e o navegador continua dali. Duas partes ao mesmo tempo: uma entra, a outra recebe 409. O que passar do tamanho combinado é recusado. Só quem começou o envio manda partes.
3. Na última parte, o servidor confere o vídeo. Se valer, o arquivo é movido para `media/dinotour/` com nome sorteado, a `Versao` é criada e o envio some. Se não, o envio e o arquivo são apagados, e a resposta é 400 com o motivo.
4. `POST /painel/dinotour/envios/<uuid>/cancelar/` apaga tudo. Pode ser feito por qualquer pessoa que administre o Dinotour.

- **Respostas em JSON:** `{"envio": "<uuid>", "recebido": n, "parte": 8388608}` no começo, `{"recebido": n, "pronto": false}` a cada parte, `{"recebido": n, "pronto": true, "classe": "8k"}` no fim e `{"erro": "..."}` nas recusas.
- **Limites:** até 2 GiB por arquivo, e o disco precisa ficar com 10 GB livres depois dele e do que falta nos outros envios abertos; senão, 400 com o motivo já no passo 1. Até 3 envios abertos por pessoa.
- O arquivo em andamento fica em `media/dinotour-envios/<uuid>.parte`, que o Nginx não alcança.
- Envio parado há mais de 24 horas é apagado, linha e arquivo, ao começar outro envio e por `apagar_arquivos_sobrando`, que cuida também dos arquivos sem linha nas duas pastas.
- **Nginx:** `/painel/dinotour/` aceita 52 MB, para as duas fotos do cadastro juntas, com os limites de pedidos do envio de imagens. `/painel/dinotour/envios/` aceita 9 MB, sem limite de pedidos por minuto (são muitas partes), com até 5 conexões por endereço e espera de 90 segundos.

### Fotos

- **Normal:** `catalogo.imagens.processar`, como nas outras telas (10 MB, 2000 px, sem metadados).
- **360:** `catalogo.imagens.processar_360(arquivo)`, no mesmo processo separado e com a mesma vez. Aceita até 40 MB e 80 megapixels, em JPEG. Antes de regravar, exige no XMP do arquivo `GPano:ProjectionType` igual a `equirectangular`, proporção de 2 para 1 (com 1% de folga) e, se houver medidas de corte, a esfera inteira. Sem isso, recusa e explica. Guarda um JPEG de até 6000 px de largura, sem metadados.
- Quem envia escolhe o tipo. A foto "normal" com metadata 360 é aceita e mostrada como comum.
- Uma foto por envio, com o título.
- **Borrão de rosto só existe nas ações.** O formulário das fotos e o dos vídeos lembram de não publicar rosto de criança.

### Coordenadas ocultas

- O sítio tem as coordenadas **escondidas** se a opção dele estiver ligada ou se algum local ligado a ele as ocultar. O local, se a opção dele estiver ligada ou se o sítio dele as tiver escondidas, inclusive por causa de outro local. Senão, uma página mostraria o que a outra esconde. A regra fica em uma função só, usada pelas duas páginas, e o painel avisa quando a causa é o outro cadastro.
- **Desfazer a ligação nunca mostra o que estava escondido.** Ao excluir o sítio ou o local, ou ao tirar ou trocar a ligação, se as coordenadas estavam escondidas, a opção de ocultar é ligada em cada lado que fica, com registro e um aviso na tela que cita cada cadastro. Quem quiser mostrá-las desliga a opção depois, de propósito. Só há uma exceção: quem tira a ligação e desliga a opção do local no mesmo formulário é atendido se o local era o único motivo de estarem escondidas. O sítio continua escondido.
- **O vídeo é publicado como veio e pode trazer a localização gravada.** Enquanto o sítio tiver as coordenadas escondidas, a versão com `tem_local` não aparece na página nem é entregue (404), e o painel diz por quê. As fotos são regravadas sem metadados.
- Páginas, fotos e vídeos saem com `Cache-Control: no-cache`, para a mudança valer no pedido seguinte.

### Telas

| Endereço | Uso | Quem |
| --- | --- | --- |
| `/dinotour/` | mapa e, abaixo, os sítios em ordem alfabética, 24 por página (`?page=`), com a primeira foto normal | todos |
| `/dinotour/<slug>/` | descrição, coordenadas, rota, vídeos, fotos 360 e fotos | todos |
| `/dinotour/fotos/<uuid>.jpg` | foto normal ou 360 | todos |
| `/dinotour/videos/<uuid da versão>.mp4` | uma versão de um vídeo | todos |
| `/painel/dinotour/` | cadastro de sítio novo e tabela | `pode_administrar_dinotour`, como as demais |
| `/painel/dinotour/novo/` e `/painel/dinotour/<id>/` | formulário (`nome`, `descricao`, `coordenadas`, `ocultar_coordenadas`, `versao`) e, na edição, as mídias | |
| `/painel/dinotour/<id>/excluir/` | exclui o sítio com tudo dele, só por POST | |
| `/painel/dinotour/<id>/fotos/` | recebe uma foto (`titulo`, `tipo`, `foto`), só por POST | |
| `/painel/dinotour/<id>/videos/` | cria o vídeo, ainda sem arquivo (`titulo`), só por POST | |
| `/painel/dinotour/midias/<uuid>/` | muda o título; no vídeo, versões e envio | |
| `/painel/dinotour/midias/<uuid>/excluir/` e `/painel/dinotour/versoes/<uuid>/excluir/` | só por POST | |

- As telas públicas só aceitam GET e HEAD. O sítio aparece no site assim que é criado, mesmo sem mídia. O vídeo sem versão pronta não aparece.
- Formulário do sítio com `versao` antiga volta com o aviso e nada é gravado, como no local.
- **Entrega:** o Nginx entrega fotos e vídeos por `X-Accel-Redirect` para `/_enviados/dinotour/`, endereço interno que só alcança `media/dinotour/`, com pedido de trecho (`Range`), que o vídeo exige, `nosniff` e até 40 ao mesmo tempo por endereço de rede. Sem o Nginx, o Django entrega o arquivo inteiro.
- Menu público e página inicial: "Dinotour". Menu do painel: "Dinotour" para quem pode.
- **Local do turismo:** o formulário ganha `sitio` (opcional), e a página do local, o botão "Passeio 360". O campo avisa que só vale para o tipo Sítio. Sem sítio, nada aparece.

### Visão 360

- `three`, em `js/panorama.js`, carregado só na página do sítio que tem mídia 360. Nada vem de outro site.
- **Nada pesado é baixado antes do toque:** cada mídia 360 mostra o título e um botão "Abrir em 360". Só uma fica aberta por vez.
- Gira com mouse, dedo e setas do teclado, e tem botões para girar, aproximar, afastar e tela cheia. No celular, a página continua rolável fora da imagem.
- **Vídeo:** tocar e pausar, posição, som e "Qualidade", com as classes que existem. Trocar a qualidade mantém a posição e a direção do olhar.
- **Qualidade inicial:** `leve` em tela de até 768 px ou com economia de dados, `4k` nas outras. Se ela faltar, a mais próxima, primeiro para baixo. **8K só abre sozinho se for a única.** Classe que o aparelho diz não tocar, ou maior que a textura que ele aceita, fica marcada e não é escolhida.
- Se nada servir, um aviso toma o lugar do vídeo. Se a rede não acompanhar, o aviso sugere uma qualidade menor.
- Foto 360 maior que a textura do aparelho é reduzida no navegador.
- Sem JavaScript ou WebGL, aparece um aviso, e a página continua legível.

- **Quadro:** 4 por 3, com altura de até 75% da janela. Em tela cheia, ocupa o que sobra, com os controles embaixo. Onde o navegador não deixa (iPhone), a tela cheia é a da própria página, e Esc sai dela.
- **Câmera:** no centro de uma esfera, com o meio da imagem à frente e sem espelhar. Campo de visão de 75 graus, entre 30 e 95. Olha até 85 graus para cima e para baixo. Cada toque em um botão ou seta gira 15 graus; aproximar e afastar mudam o campo para 0,85 e 1,18 vez, e a roda do mouse, para 0,92 e 1,08. A imagem acompanha o dedo, e dois dedos aproximam. Teclas `+` e `-` também.
- **Controles**, nesta ordem: ←, →, ↑, ↓, +, −, "Ver nos óculos" (se houver), "Tela cheia" e "Fechar". No vídeo, antes deles: "Tocar"/"Pausar", "Tirar o som"/"Ligar o som", a posição, o tempo (`0:12 de 1:30`) e "Qualidade". Embaixo: "Arraste a imagem com o mouse ou o dedo, ou use as setas do teclado. Para rolar a página no celular, arraste fora da imagem."
- **Aviso de rede:** aparece quando o vídeo para por 4 segundos ou pela terceira vez. O vídeo começa a tocar sozinho depois do toque em "Abrir em 360", se o navegador deixar.
- Só desenha quando algo muda. Fechar devolve o foco ao botão "Abrir em 360" e solta a memória do vídeo e da imagem.

### Log

Na seção `dinotour`, com `item` igual a `Sítio <nome>`: `criou`, `alterou` (nomes dos campos, com `ocultar coordenadas: sim`, sem os valores das coordenadas) e `excluiu`. As mídias entram como `alterou` do sítio, com `detalhe` `vídeo criado: <título>`, `vídeo enviado: <título> (8K)`, `versão excluída: <título> (8K)`, `foto enviada: <título>`, `foto 360 enviada: <título>`, `título alterado: <título novo>`, `mídia excluída: <título>`. No turismo, ligar ou desligar o sítio entra como o campo `sítio do Dinotour`.

### Mapa em `/dinotour/`

- **Leaflet 1.9.4** do npm (BSD-2), montado em `js/mapa.js`, com o CSS em `css/leaflet.css`. Biblioteca, estilos e marcadores saem do portal. Só o desenho do mapa vem de fora.
- **Desenho do mapa:** `PORTAL_MAPA_URL` (padrão: o OpenTopoMap, como no original) e `PORTAL_MAPA_CREDITO`. O navegador manda só a origem do portal como referência (`referrerPolicy: 'origin'`), que serviços de mapa costumam exigir. Padrões:
  - `PORTAL_MAPA_URL`: `https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png`, com aproximação até 17.
  - `PORTAL_MAPA_CREDITO`: `Dados do mapa: © colaboradores do OpenStreetMap, SRTM | Desenho: © OpenTopoMap (CC-BY-SA)`, com os três nomes e a licença em links. É HTML escrito por quem configura o servidor, sempre à vista no canto do mapa.
  - **Termos do OpenTopoMap**, lidos em 2026-12-23 por resultado de busca da página oficial (https://opentopomap.org/about#verwendung): uso livre e grátis com o crédito, e em outros sites desde que não sobrecarregue o servidor deles. É um serviço voluntário, sem garantia. Baixar o mapa em massa não está previsto: o portal não guarda cópias.
- **Dados na própria página**, em `json_script` com o id `sitios-do-mapa`, sem endereço de API: lista de `{nome, descricao, latitude, longitude, foto, pagina, rota, foto360, video}`, só dos sítios de `coordenadas.sitios_a_mostra()`. Nenhuma consulta a mais por sítio.
  - `latitude` e `longitude`: números. `foto`: endereço da primeira foto normal, ou `""`.
  - `foto360`: `/dinotour/<slug>/#midia-<hex>` da primeira foto 360, ou `""`. `video`: o mesmo para o primeiro vídeo com versão pronta, ou `""`.
- **Marcador:** azul quando há foto 360 ou vídeo pronto; vermelho quando não há. O desenho de dentro também muda, e o texto do marcador diz `<nome>` ou `<nome> (sem vídeo nem foto 360)`. O nome aparece ao apontar ou focar. Uma legenda explica as duas cores.
- **Cartão:** foto (ou "Imagem indisponível"), nome, descrição, "Ver vídeo 360", "Entrar em 360°", "Traçar rota" e "Página do sítio". Montado com `textContent`, nunca com HTML vindo do cadastro. Rola por dentro se for longo.
- O zoom se ajusta a todos os sítios, com 10% de folga, e com um só sítio para em 14. Sem nenhum à mostra, o mapa não aparece.
- **Abaixo do mapa fica a lista de sítios**, em ordem alfabética e com páginas. Ela serve a quem não usa o mapa, não tem JavaScript ou procura um sítio de coordenadas ocultas. Se o desenho do mapa não carregar, os marcadores e a lista continuam.
- O mapa fica abaixo do cabeçalho fixo e não prende a rolagem da página: a roda do mouse só aproxima depois de um clique nele.
- **Chegar por `#midia-<hex>`:** a página do sítio abre aquela mídia em 360 sem outro toque, porque a pessoa já a escolheu no cartão. Sem o `#`, nada muda.
- As páginas públicas do Dinotour usam `interna.html`, como as outras.

### Visual das páginas públicas

Cores, fontes, cantos e espaços são os do tema (`src/styles/tema.css`), e as classes, as de `frontend/src/site.css` (veja `padrao-visual` e `visual-site`). O que é só do mapa fica em `frontend/src/mapa.css`.

**`/dinotour/`**, de cima para baixo:

1. Faixa de título: migalhas "Início / Dinotour", título "Dinotour" e a frase "Os sítios da Bacia do Rio do Peixe em fotos e vídeos de 360 graus."
2. Mapa na largura do miolo (`--container-site`), altura de 70% da janela, entre 24 e 44 rem, borda de 2 px `folhelho`, cantos `--radius-seixo` e sombra dura de 4 × 5 px, como os cartões. Botões de aproximar e afastar à esquerda, em cima; crédito à direita, embaixo.
3. Legenda em uma linha: marcador azul "Com vídeo ou foto 360" e marcador vermelho "Ainda sem vídeo nem foto 360".
4. Título "Todos os sítios" e a grade de cartões (`grade`, `cartao`): foto em 4 por 3, ou a ilustração de pegadas se não houver, e o nome. Depois, as páginas.

**Marcador:** gota de 30 × 42 px com contorno claro. Azul `#235789`, com um círculo claro por dentro; vermelho `#b3261e`, com um traço claro. Com foco ou mouse em cima, a etiqueta com o nome aparece acima dele.

**Cartão do mapa:** largura de 320 px (280 no celular), altura de até 70% do mapa com rolagem interna, fundo verde-oliva `#5d6148` como no original, texto claro, cantos de 10 px. A foto ocupa o topo, com 160 px de altura, cortada para preencher. Abaixo, com 20 px de margem: nome em fonte de título, descrição, e os botões na ordem "Ver vídeo 360" (ocre, largura inteira), "Entrar em 360°" (ocre, largura inteira), "Traçar rota" e "Página do sítio" (claros, lado a lado). Botão redondo de fechar no canto da foto. Esc fecha e devolve o foco ao marcador.

**`/dinotour/<slug>/`:** faixa de título com migalhas "Início / Dinotour / nome", nome como título (`cab-titulo-longo` acima de 40 caracteres). No miolo: descrição, "Como chegar", "Vídeos 360", "Fotos 360" e "Fotos". Cada mídia 360 é um bloco claro com título e o botão "Abrir em 360", que dá lugar à visão. As fotos ficam em grade, cada uma abrindo o arquivo inteiro.

### Realidade virtual

- Só nas fotos 360. Quando `navigator.xr` diz que aceita `immersive-vr`, a visão ganha o botão "Ver nos óculos". Sem suporte, ou fora de HTTPS, o botão não existe.
- Usa o WebXR do `three`, com a pessoa no centro da esfera. Ao sair dos óculos, a visão na tela volta como estava.

### Cadastro em uma tela

- `/painel/dinotour/` mostra o formulário de sítio novo, com `foto` (normal) e `foto_360`, as duas opcionais, e a tabela. O formulário é enviado para `/painel/dinotour/novo/`; com erro, a mesma tela volta com o que foi digitado, menos os arquivos. Um GET em `novo/` mostra a mesma tela.
- As fotos seguem as regras do envio de uma foto, inclusive a metadata 360. **Ou tudo é gravado, ou nada:** foto recusada não deixa um sítio pela metade.
- O título de cada uma é gerado: `Foto de <nome>` e `Vista em 360 graus de <nome>`, cortado em 120 caracteres. Dá para mudar depois.
- No log, o sítio entra como `criou`, e cada foto como `alterou`, igual ao envio de uma foto.
- Tabela: a primeira foto normal, pequena (ou "Sem foto", mesmo que haja foto 360), nome com as coordenadas embaixo (e `ocultas` quando for o caso), quantas fotos, quantas fotos 360, quantos vídeos prontos, e as ações Editar, Ver a página e Excluir. Excluir pede confirmação e usa POST.
- **Visual:** o do painel. Título "Dinotour"; bloco claro "Adicionar novo sítio", com até 32 rem de largura, campos na ordem nome, descrição, coordenadas, ocultar coordenadas, foto do sítio e foto 360, o lembrete sobre rosto de criança e o botão "Salvar sítio"; depois "Sítios cadastrados (n)" e a tabela, que rola para os lados em tela estreita sem empurrar a página. A foto da tabela tem 48 × 48 px.
- Depois de criar, a pessoa vai para a edição do sítio, onde envia vídeos e mais mídias.

### Edição do sítio e das mídias

**`/painel/dinotour/<id>/`**, de cima para baixo:

1. Ligação "Todos os sítios", nome do sítio e o botão "Ver a página".
2. "Vídeos e fotos (n de 40)": grade de 1, 2 ou 3 colunas conforme a largura. Cada bloco tem a foto (só nas normais), o tipo em um selo, o título, as versões do vídeo ou "Sem arquivo: ainda não aparece no site." e o botão "Abrir".
3. "Enviar uma foto" (título, tipo e arquivo) e "Novo vídeo 360" (só o título; o arquivo é enviado na tela seguinte), cada um com o lembrete "Não publique foto em que apareça rosto de criança. Aqui não há borrão de rostos.", com "vídeo" no segundo. Os dois somem com 40 mídias.
4. "Dados do sítio": o formulário, com o aviso de que um local do turismo esconde as coordenadas, quando for o caso.
5. "Excluir o sítio", que abre a confirmação e diz que tudo é apagado, que os locais ligados ficam sem o passeio 360 e que coordenadas escondidas continuam escondidas.

**`/painel/dinotour/midias/<uuid>/`:** ligação de volta ao sítio, título e tipo. Na foto, a imagem. No vídeo:

1. "Versões": classe, medidas, tamanho e codec de cada uma, com o aviso sobre a localização gravada, "Excluir" com confirmação, quais classes faltam e o aviso de quando só há 8K.
2. "Enviar o arquivo", enquanto faltar alguma classe: as regras do arquivo, a escolha dele, a barra de progresso com quantidade enviada, velocidade e tempo que falta, e os botões "Enviar" e "Cancelar o envio", que pede confirmação. Se há um envio parado, diz a porcentagem e quem começou, e pede o mesmo arquivo. Depois de uma queda, tenta de novo sozinho até 10 vezes, com espera de 1 a 30 segundos. No fim, a página recarrega.

Embaixo, nas duas: "Título", para mudar, e "Excluir esta mídia", com confirmação.

### Importação

`python manage.py importar_dinotour <pasta>`, com uma cópia do repositório original. Só lê a pasta. Os dados não entram neste repositório.

- Lê a tabela `site` de `app.db`, aberta só para leitura. Se faltar o arquivo, a tabela ou uma coluna, recusa com o motivo.
- **Cada sítio** vira um `Sitio` com nome, descrição sem espaços sobrando e coordenadas com 6 casas. O nome `Vale dos Dionssauros` é corrigido para `Vale dos Dinossauros`. Os outros vão como estão.
- **Rodar de novo:** o sítio é reconhecido pelo slug do nome, que não muda ao renomear. O que já existe, importado ou cadastrado à mão, fica como está, sem receber foto. O excluído no painel **não volta**, porque pode ter saído por mostrar um lugar ou um rosto que não devia: o comando diz qual pulou, e quem o quiser cadastra de novo. Ele é reconhecido pelo identificador, que a exclusão grava no `detalhe` do log (`identificador: <slug>`), ou pelo nome, nas exclusões antigas. Depois de um ano, quando o log é apagado, ele volta a ser importado.
- **Lugar já escondido no portal:** se houver, a menos de 0,001 grau (cerca de 110 m), um local do turismo ou outro sítio que o público não vê no mapa, pela mesma regra das páginas (a opção dele ou a de quem está ligado a ele), o sítio entra com as coordenadas ocultas, e o comando avisa.
- **Fotos:** `static/uploads/<photo_filename>` como foto normal e `static/vr_uploads/<image_vr_filename>` como foto 360, com os títulos do cadastro. São regravadas em JPEG com as medidas do portal e sem metadados, no mesmo processo separado do painel, com os mesmos limites de pixels, memória e tempo. Não valem aqui o limite de tamanho do arquivo nem a exigência da metadata 360: a foto 360 da Lagoa dos Patos, aprovada pelo usuário, perdeu a metadata ao ser editada, e o banco original já diz que ela é 360. A proporção de 2 para 1 continua obrigatória.
- `app.db` que é um atalho é recusado. Nome de arquivo com pasta, atalho ou inexistente, e foto que não abre: o sítio entra sem ela, e a saída avisa.
- Linha com nome vazio ou acima de 120 caracteres, descrição acima de 5.000 ou coordenada impossível é pulada, com aviso. De duas linhas com o mesmo slug, vale a primeira.
- Tudo em uma transação, com os arquivos apagados se falhar. Sem log, como nos outros comandos.
- **Saída:** quantos criou, quantos já existiam, os que tinham vídeo no YouTube (para enviar depois) e o aviso de que tudo já está público, com o pedido de rever as fotos e os nomes sem acento.

## Risks / Trade-offs

- **Banda.** A 80 Mbps por vídeo, taxa suposta, 20 pessoas em 8K pedem 1,6 Gbps. As versões menores reduzem isso, mas só se forem enviadas.
- H.265 não toca em todo navegador, e o portal não converte. Recomendar H.264 na versão leve.
- A localização gravada dentro da imagem ou do som de um vídeo não é procurada.
- Os vídeos ocupam o disco: a estimativa é de até 230 GB com 32 sítios. As cópias de segurança precisam contar com isso.
- A metadata prova que o arquivo se declara 360, não que a imagem o seja.
