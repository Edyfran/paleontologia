# Design

## Context

`contas.permissoes.pode_cadastrar_modelo(usuario)` diz quem cadastra: o administrador do portal, o da seção `biblioteca-3d` e quem tem a permissão avulsa `pode_modelos_3d`.

## Goals / Non-Goals

**Goals:** cadastro, lista e página pública de cada modelo, visualização em 3D, download e versão leve.

**Non-Goals:** fotos do modelo e outros formatos além de STL (3MF, OBJ).

## Decisions

### Dados (app `modelos3d`, modelo `Modelo`)

- `nome` (até 120), `slug` (único, gerado na criação, não muda ao renomear), `descricao` (até 3.000, opcional), `autor` (até 200, obrigatório), `licenca` (obrigatória, da lista abaixo), `original` e `leve` (arquivos), `triangulos` (do original), `criado_em`.
- **Licenças:** `cc0`, `cc-by`, `cc-by-sa`, `cc-by-nc`, `cc-by-nc-sa`, todas 4.0 menos a CC0 1.0. São as que permitem redistribuir. A página mostra o nome e a ligação para o texto da licença em português, em `creativecommons.org`. Autor e licença entram porque nem todo modelo aberto pode ser redistribuído.
- **Publicação direta**, sem aprovação: quem pode cadastrar já é de confiança da seção. O modelo só aparece com os dois arquivos prontos.

### Arquivos

- **STL binário ou em texto**, conferido pelo conteúdo, até **100 MB** (cerca de 2 milhões de triângulos no binário). O tamanho é escolha de projeto e pode mudar. O binário é reconhecido pelo tamanho exato, antes de tentar o texto, porque há binário que começa com a palavra `solid`. No texto, cada linha tem até 10.000 caracteres. Recusa arquivo cortado, sem triângulos, ou com coordenada que não é número finito.
- **Original:** guardado sem nenhuma mudança, com nome sorteado no disco, em `media/modelos/`. O nome enviado não é guardado.
- **Versão leve:** STL binário com no máximo 100 mil triângulos (5 MB), nas mesmas coordenadas. Modelo que já tem até 100 mil é só regravado em binário, com cabeçalho em branco. Acima disso, os vértices repetidos são unidos e a malha é simplificada com `fast-simplification` (NumPy). Versões fixas em `requirements.txt`.
- **Processo separado**, como nas imagens: limite de 40 segundos e de 3 GB de memória, sem as variáveis de ambiente do portal. Só uma conversão por vez no servidor inteiro, com trava no banco (`pg_try_advisory_lock`). Quem espera mais de 15 segundos recebe o aviso de servidor ocupado. Se falhar, nada fica gravado, e o formulário explica.
- **Só converte se o resto do formulário estiver certo.**
- **Trocar ou excluir** apaga os arquivos antigos do disco depois que a transação termina. Se a gravação falhar, os novos são apagados.
- `apagar_arquivos_sobrando` cuida também de `media/modelos/`.
- **Nginx:** em `/painel/modelos/`, corpo de até 110 MB, os mesmos limites de pedidos do envio de imagens e espera de 90 segundos pela resposta.

### Telas

| Endereço | Uso | Quem |
| --- | --- | --- |
| `/modelos-3d/` | lista pública, em ordem alfabética, 24 por página (`?page=`) | todos |
| `/modelos-3d/<slug>/` | página do modelo | todos |
| `/modelos-3d/<slug>/leve.stl` | versão leve | todos |
| `/modelos-3d/<slug>/original.stl` | download do original | todos |
| `/painel/modelos/` | lista para administrar | `pode_cadastrar_modelo` |
| `/painel/modelos/novo/` | cadastro (`nome`, `descricao`, `autor`, `licenca`, `arquivo`) | `pode_cadastrar_modelo` |
| `/painel/modelos/<id>/` | edição, com `arquivo` opcional para trocar | `pode_cadastrar_modelo` |
| `/painel/modelos/<id>/excluir/` | exclusão, só por POST, com confirmação na lista | `pode_cadastrar_modelo` |

- **Quem entrega os STL no servidor é o Nginx:** o Django confere o modelo e responde com `X-Accel-Redirect`, e o Nginx lê o arquivo de um endereço interno, com o volume dos enviados montado só para leitura. Assim, um download lento não ocupa o portal nem cria cópia no disco, e o download interrompido continua de onde parou. São até 40 downloads ao mesmo tempo por endereço de rede, para caber uma turma de escola. A variável `PORTAL_NGINX_ENTREGA=1`, posta pelo `compose.yaml`, liga esse modo. Sem ela, como na máquina de quem desenvolve, o Django entrega.
- **Visitante sem login não envia arquivo:** um POST em `/painel/` sem login vai para `/entrar/` antes de o corpo ser lido.
- As telas públicas só aceitam GET e HEAD. Os arquivos saem como `model/stl` com `nosniff`; o original como anexo, com nome `<slug>.stl`.
- **Cache:** a página aponta para `leve.stl?v=<nome no disco, sem extensão>`, que muda quando o arquivo é trocado. Com `?v=`, o navegador guarda a versão leve por 30 dias.
- **Página do modelo:** nome, visualizador, descrição, autor, licença, tamanho do arquivo e número de triângulos, e o botão "Baixar STL" com o tamanho.
- A página inicial e o menu do site levam à biblioteca. O menu do painel tem "Modelos 3D" para quem pode.

### Visualizador

- `three` com `STLLoader` e `OrbitControls`, juntado em um arquivo só (`js/visualizador.js`) por `esbuild` no `npm run build`, com versões fixas. Só a página do modelo carrega esse arquivo. Nada vem de outro site.
- Centraliza e enquadra o modelo, com o eixo Z do STL para cima. Gira com o mouse ou o dedo e tem botões "Girar para a esquerda", "Girar para a direita", "Aproximar", "Afastar" e "Voltar ao início", que funcionam pelo teclado. Não gira sozinho. No celular, a página continua rolável.
- Desenha só quando algo muda, para não gastar bateria.
- **Aparência:** a malha tem a cor arenito escuro (`#c9a777`) e facetas aparentes. A câmera abre em 40 graus, vendo o modelo de frente, um pouco de lado e de cima (direção `0.6, -1, 0.5`). Cada toque em girar move 22,5 graus; aproximar e afastar mudam a distância para 0,8 e 1,25 vez. Não dá para arrastar o modelo para fora do quadro.
- Mostra "Carregando" até abrir. Sem WebGL, sem JavaScript ou com erro, mostra um aviso, e o download continua funcionando.

### Log

Na seção `biblioteca-3d`, com `item` igual a `Modelo 3D <nome>`: `criou`, `alterou` (com os nomes dos campos que mudaram; sem mudança, não registra) e `excluiu`.

## Layout das telas

- **Lista (`/modelos-3d/`):** título "Modelos 3D" e a frase "Modelos de paleontologia para ver no navegador, baixar e imprimir." Grade de cartões com uma ilustração (pegadas e estratos, alternadas, porque o modelo não tem foto), o selo "3D", o nome, o autor e a licença. Vazia: "Nenhum modelo publicado ainda."
- **Modelo:** o quadro do visualizador (quadrado no celular, 4 por 3 nas telas maiores), os cinco botões, uma linha que ensina a girar e aproximar, a descrição, a lista com autor, licença, tamanho e triângulos, e o botão "Baixar STL (tamanho)".
- **Painel:** "Novo modelo" e a lista completa, sem páginas. Cada item tem "Editar", "Ver a página" e "Excluir", que abre a confirmação "O modelo sai do site e os arquivos são apagados."
- **Formulário:** nome, descrição, autor ("Quem fez o modelo: pessoa, laboratório ou instituição."), licença ("Só entra modelo que pode ser redistribuído.") e arquivo STL.

## Risks / Trade-offs

- A conversão usa até 2 GB de memória no pior caso (2 milhões de triângulos soltos).
- Quem pode cadastrar consegue ocupar o conversor com arquivos feitos para demorar. Os outros recebem o aviso de servidor ocupado.
- Um STL pode trazer texto no cabeçalho. O original é entregue como veio.
