# Desenvolvimento do portal (Django)

## Subir com Docker

1. Copie `.env.exemplo` para `.env` e preencha as obrigatórias. Para sortear a chave e as duas senhas, rode `openssl rand -hex 32` uma vez para cada.
2. Rode `docker compose up --build -d`.
3. Abra <http://localhost:8080>. `/saude/` responde 200 quando o banco está no ar.
4. Para parar: `docker compose down`. Os dados ficam nos volumes (`down -v` apaga).

O portal só abre na própria máquina, porque ainda não há HTTPS. A porta muda em `PORTAL_PORTA`.

O portal ainda responde só por HTTP. Não publique na internet antes da mudança que trata do HTTPS.

## Entrar no painel

O portal começa sem nenhuma conta. Crie o primeiro administrador do portal, que escolhe a própria senha:

```sh
docker compose exec web python manage.py createsuperuser
```

Depois entre em <http://localhost:8080/entrar/>. As outras pessoas são cadastradas pelo painel, com uma senha provisória que elas trocam na primeira entrada.

Depois de 5 senhas erradas na mesma conta, vindas do mesmo endereço, ou 30 somando todos, a entrada fica bloqueada por 15 minutos. Redefinir a senha pelo painel destranca.

O endereço vem do cabeçalho `X-Real-IP`, que o Nginx do portal regrava. **Se outro proxy entrar na frente dele** (para o HTTPS, por exemplo), configure o Nginx para ler o endereço original (`set_real_ip_from` e `real_ip_header`). Sem isso, todos chegam com o endereço do proxy e o limite de 5 passa a valer para a conta inteira.

## Registro de atividades

`/painel/registros/` mostra quem fez o quê. Para apagar o que passou de um ano:

```sh
docker compose exec -T web python manage.py apagar_registros_antigos
```

O comando não roda sozinho: **agende-o no servidor** (cron, por exemplo, uma vez por dia).

Toda tela nova do painel que cria, altera, exclui, publica, aprova ou recusa algo chama `registro.servicos.registrar(autor, acao, item, secao=..., detalhe=...)` dentro da mesma transação (`transaction.atomic`) da ação. Se nada mudou ou a ação foi recusada, não registre. Nunca grave senha nem o texto do conteúdo; em `detalhe`, diga quais campos mudaram.

## Imagens enviadas

Ficam em `media/portfolios/` (no Docker, no volume `enviados`), com nome sorteado. O servidor regrava cada imagem em JPEG, com no máximo 2000 px e sem metadados (a localização do celular some); o original não é guardado. O Nginx não publica a pasta: quem entrega é `/painel/imagens/<id>/`, que confere a permissão. Arquivo que não está no conteúdo aprovado nem em um envio pendente é apagado. A foto do guia segue as mesmas regras, em `media/guias/`, com até 640 px.

Se um processo morrer no meio de um envio, pode sobrar arquivo. Este comando apaga as sobras com mais de um dia. **Agende-o no servidor de hora em hora**, por causa das fotos das ações:

```sh
docker compose exec -T web python manage.py apagar_arquivos_sobrando
```

## Catálogo público e PDFs

As páginas ficam em `/artesanato/`. Os PDFs são montados pelo WeasyPrint (precisa da biblioteca Pango, já instalada na imagem Docker) e guardados em `media/catalogo/`. As imagens da equipe e dos realizadores ficam em `media/catalogo-creditos/`. O Nginx só entrega `catalogo/` e `portfolios/` depois que o Django confere o pedido.

Quando o que é público muda, o portal inicia sozinho, em outro processo, o comando abaixo, que refaz só os PDFs desatualizados. Enquanto um PDF não está em dia, o download responde que ele está sendo atualizado. O PDF completo de 100 artesãos com 4 fotos cada levou cerca de 20 segundos e 300 MB de memória em um teste: reserve essa folga, que cresce com o catálogo. Para rodar à mão:

```sh
docker compose exec -T web python manage.py gerar_catalogos
```

A fonte é a JetBrains Mono, em `catalogo/fontes/` (licença OFL). As artes, tiradas do catálogo de referência com autorização, ficam em `catalogo/static/catalogo/` e servem ao PDF e às páginas. O estilo do PDF está em `templates/catalogo/pdf/`. Ao mudar o desenho ou uma arte, suba `VERSAO` em `catalogo/pdf.py`, para os PDFs serem refeitos. As texturas e os ícones só das páginas ficam em `catalogo/static/catalogo/pagina/`, e o estilo delas em `frontend/src/catalogo.css`.

### Realizadores

Cadastra as seis instituições do catálogo, com os logos. São dados de verdade e podem ir ao ar. Só grava se ainda não houver nenhum realizador:

```sh
docker compose exec -T web python manage.py carregar_realizadores
```

A equipe não vem no código: cadastre-a no painel, em "Equipe e realizadores".

## Dados fictícios para testar

**Só em um portal de teste.** O comando preenche todas as áreas com dados inventados, já publicados: dez artesãos, dois guias, quatro sítios do Dinotour (sem vídeo), seis locais, dois roteiros, ações, números do infográfico e três modelos 3D. As imagens e os modelos são desenhados pelo próprio comando. Ele também cria uma conta para cada papel e deixa um perfil e um roteiro esperando aprovação.

1. No `.env`, ponha `PORTAL_EXEMPLOS=1`.
2. Recrie o contêiner do portal, para ele ler a variável, e carregue:

```sh
docker compose up -d web
docker compose exec -T web python manage.py carregar_exemplos
```

3. Anote a senha que aparece no fim. Ela é sorteada a cada execução, vale para todas as contas de teste e **é mostrada uma vez só**. Perdeu? Rode o comando de novo: sai outra, e a anterior deixa de valer.
4. Entre em <http://localhost:8080/entrar/> com uma das contas:

| Conta | Papel |
| --- | --- |
| `teste-administrador` | administrador do portal |
| `teste-admin-artesaos`, `teste-admin-turismo`, `teste-admin-dinotour`, `teste-admin-reflorestamento`, `teste-admin-educacao`, `teste-admin-biblioteca-3d` | administrador da seção |
| `teste-artesao` | artesão |
| `teste-guia` | guia |
| `teste-modelos-3d` | cuida da biblioteca 3D |
| `teste-infografico` | edita os números do infográfico |

Rodar de novo cria só o que falta. O que foi editado fica como está.

### Apagar

**Antes de publicar o portal, apague os exemplos.** Desligar `PORTAL_EXEMPLOS` não apaga nada: os dados e a conta de administrador de teste continuariam no ar.

```sh
docker compose exec -T web python manage.py apagar_exemplos
```

As categorias ficam, e os cadastros de verdade não são tocados. O que um exemplo ganhou pelo painel sai junto com ele. Um local ou sítio de exemplo usado por um cadastro de verdade fica, e a saída diz qual e por quê. Se uma conta de teste cadastrou alguém ou mudou o acesso de alguém, a saída cita essas pessoas: **confira cada uma em `/painel/pessoas/`**, porque elas continuam ativas. Um vídeo que uma conta de teste enviava pela metade perde o envio. Uma conta de teste citada no registro de atividades não é apagada: fica sem papel, sem senha e desativada.

Depois, deixe `PORTAL_EXEMPLOS` vazio no `.env` e rode `docker compose up -d web` de novo.

## Portal de teste no Render

Um portal grátis e descartável, para mostrar e testar. **Não ponha nada de verdade nele:** qualquer pessoa com o endereço o vê, e tudo é apagado a cada subida.

1. Entre no [Render](https://dashboard.render.com) com a sua conta.
2. Abra <https://render.com/deploy?repo=https://github.com/Edyfran/paleontologia/tree/portal-django>. O Render lê o `render.yaml` e mostra um serviço e um banco, os dois grátis. Confirme.
3. Quando o serviço estiver no ar, abra o endereço que aparece no alto da página dele. O conteúdo de exemplo surge alguns minutos depois.
4. A senha das contas de teste fica em "Logs", na linha "Senha das contas de teste". As contas são as de [Dados fictícios](#dados-fictícios-para-testar).

O que esperar do plano grátis:

- Depois de 15 minutos sem visita, o serviço dorme. A visita seguinte espera alguns minutos, encontra o portal como novo, e **a senha muda**.
- O banco vence 30 dias depois de criado. Para continuar, apague o serviço e o banco no Render e refaça os passos.
- Fotos comuns e modelos 3D de até uns 25 MB cabem na memória. Foto 360 grande e STL perto de 100 MB podem falhar ou reiniciar o serviço.
- Mudança nova na `portal-django` não vai sozinha: no serviço, use "Manual Deploy".

## Modelos 3D

O STL enviado (até 100 MB) e a versão leve (até 100 mil triângulos) ficam em `media/modelos/`, no mesmo volume das imagens. O servidor converte um modelo por vez, em um processo separado, que no pior caso usa cerca de 2 GB de memória: reserve essa folga no servidor. O `apagar_arquivos_sobrando` apaga também as sobras desta pasta.

## Fotos das ações e borrão de rostos

A foto enviada é regravada como as outras imagens (até 2000 px, sem metadados) e os rostos são procurados no próprio servidor, com o modelo YuNet pelo OpenCV (`opencv-python-headless`). O modelo e a licença dele (MIT) ficam em `acoes/modelo/`. Nada é enviado a outro serviço. A detecção roda em um processo separado, uma por vez em cada processo do portal, sem as variáveis de ambiente dele e com limite de tempo, CPU e memória. Se ela falhar, a foto é recusada. **A detecção erra**: quem publica confere cada foto e cobre com o pincel o que faltou.

- `media/acoes/`: fotos confirmadas, já borradas. O Nginx as entrega por `/_enviados/acoes/`, depois que o Django confere que a ação está publicada.
- `media/acoes-rascunho/`: fotos **sem borrão**, esperando a confirmação por no máximo 24 horas. O Nginx não as alcança. **Deixe esta pasta, e também `media/temporarios/` (onde passam os envios), fora das cópias de segurança.** No Docker elas estão no volume `enviados`.

Foto sem confirmação é apagada depois de 24 horas quando alguém abre `/painel/acoes/` ou envia fotos, e pelo comando `apagar_arquivos_sobrando`. O arquivo que sobrar de uma falha, sem linha no banco, sai com uma hora, nos mesmos momentos. Como o portal pode passar dias sem que ninguém faça isso, **o comando precisa rodar de hora em hora**.

## Turismo

Só quem administra a seção de turismo cadastra locais. O local do tipo Sítio pode apontar para um sítio do Dinotour. Ocultar as coordenadas em um dos dois cadastros esconde nos dois. Excluir um deles, ou desfazer a ligação, não mostra o que estava escondido: a opção é ligada no cadastro que fica. Ocultar as coordenadas tira o dado das respostas do portal, mas ele continua no banco e nas cópias de segurança, e quem o viu enquanto era público continua com ele.

## Dinotour

Quem administra a seção `dinotour` cadastra os sítios em `/painel/dinotour/`, com fotos normais, fotos 360 e vídeos 360 (até 40 mídias por sítio). Publica direto, sem aprovação. **Não há borrão de rostos aqui**: não publique rosto de criança.

### Cadastro em uma tela

`/painel/dinotour/` reúne o formulário de sítio novo, com uma foto e uma foto 360 (as duas opcionais), e a tabela dos sítios. Se uma foto for recusada, nada é gravado. Os títulos das fotos são gerados e podem ser mudados depois, assim como os vídeos e as outras mídias, na edição do sítio. O Nginx aceita 52 MB em `/painel/dinotour/`, para as duas fotos juntas.

### Mapa

`/dinotour/` abre no mapa dos sítios de coordenadas públicas (Leaflet 1.9.4, montado por `npm run build`), com a lista de sítios abaixo. Biblioteca, estilos e marcadores saem do portal. Só o desenho do mapa vem de fora, direto para o navegador de quem visita, que manda a origem do portal como referência.

| Variável | Padrão (vazio) |
| --- | --- |
| `PORTAL_MAPA_URL` | `https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png` |
| `PORTAL_MAPA_CREDITO` | colaboradores do OpenStreetMap, SRTM e OpenTopoMap (CC-BY-SA), com links |

O crédito é HTML e fica sempre no canto do mapa: ao trocar o serviço, troque os dois. O [OpenTopoMap](https://opentopomap.org/about#verwendung) é um serviço voluntário, sem garantia: o uso é livre com o crédito, desde que não sobrecarregue o servidor deles. O portal não guarda cópia do mapa.

### Importar o Dinotour original

O comando lê uma cópia do repositório original (a tabela `site` de `app.db` e as fotos em `static/`), sem mudar nada nela. Pelo Docker, com o portal no ar, a partir da pasta do portal:

```sh
git clone https://github.com/IntegraMaker/dinotour ../dinotour-original
git -C ../dinotour-original checkout 924e4b9
docker compose run --rm -v "$PWD/../dinotour-original:/origem:ro" web python manage.py importar_dinotour /origem
```

Cria os sítios que faltam, com a foto e a foto 360 regravadas em JPEG e sem metadados. Rodar de novo não duplica nem desfaz o que foi mudado no painel: o sítio é reconhecido pelo identificador feito do nome. **Um sítio excluído no painel não volta**, enquanto a exclusão estiver no registro de atividades (um ano): o comando diz qual pulou. Se o portal já esconder um local ou outro sítio no mesmo lugar, o sítio entra com as coordenadas ocultas. Os vídeos, que lá eram endereços do YouTube, não vêm: a saída lista os sítios que os tinham, para enviar o arquivo pelo painel.

Os dados e as fotos do original não entram neste repositório. **O que é importado fica público na hora.** Reveja antes as fotos da cópia (rosto de criança, placa de carro, imagem que não é do lugar) e tire as que não devem ir. Depois, confira os nomes sem acento no painel.

### Origem do código

O mapa, o cartão, o marcador por situação, o cadastro em uma tela e a tabela partem de <https://github.com/IntegraMaker/dinotour>, commit `924e4b9`. **Esse repositório não tem arquivo de licença**: confirme com quem o escreveu a permissão de uso antes de redistribuir o portal.

### Arquivos e disco

Tudo fica em `media/` (no Docker, no volume `enviados`):

- `media/dinotour/`: fotos regravadas, sem metadados, e vídeos publicados **como foram enviados**. O Nginx os entrega por `/_enviados/dinotour/`, com pedido de trecho (`Range`), depois que o Django confere o pedido.
- `media/dinotour-envios/`: vídeos pela metade (`<envio>.parte`). O Nginx não os alcança, e eles **podem ficar fora das cópias de segurança**. O envio parado há mais de 24 horas é apagado quando alguém começa outro e por `apagar_arquivos_sobrando`, que também tira os arquivos sem linha no banco das duas pastas.

Vídeo ocupa muito disco: a estimativa é de até 230 GB com 32 sítios. **As cópias de segurança precisam contar com isso.** O portal só começa um envio se, depois dele, sobrarem 10 GB livres.

### Limites

| O quê | Limite |
| --- | --- |
| Foto normal (JPEG, PNG ou WebP) | 10 MB; guardada com até 2000 px |
| Foto 360 (JPEG equirretangular, 2 para 1, esfera inteira) | 40 MB e 80 megapixels; guardada com até 6000 px de largura |
| Vídeo (MP4 com H.264, H.265, VP9 ou AV1) | 2 GiB e 8192 px de largura |
| Envios de vídeo abertos | 3 por pessoa |

### Envio do vídeo

O navegador manda o arquivo em partes de 8 MB (precisa de JavaScript). Se a conexão cair, ele tenta de novo sozinho; depois de fechar a página, basta escolher o mesmo arquivo. O portal reconhece o "mesmo arquivo" pelo tamanho e pela data de modificação. Na última parte o servidor confere o MP4 e a metadata 360, e só então publica.

Cada vídeo aceita três versões, e a classe sai da largura: 8K (7000 px ou mais), 4K (de 3000 a 6999) e leve (menos de 3000). O 8K sozinho não toca em parte dos aparelhos.

O portal não converte vídeo. Ao converter fora dele:

- use **H.264 na versão leve**, que toca em quase todo aparelho (H.265 não toca em todo navegador);
- em H.265, a marca `hvc1` toca no Safari e a `hev1` não (no `ffmpeg`, `-tag:v hvc1`);
- **confira que a metadata 360 foi mantida**: muitos conversores a descartam. O Spatial Media Metadata Injector, do Google, a põe de volta.

Um vídeo pode trazer a localização gravada, e ele é publicado como veio. Com as coordenadas do sítio ocultas, essa versão sai do ar. Na dúvida, o portal considera que o vídeo traz a localização (legenda, faixa de dados da câmera ou caixa que ele não conhece). O que estiver escrito dentro da própria imagem não é conferido: para um sítio que precisa ficar oculto, tire a localização antes de enviar.

## Usuários do banco

Na primeira subida, com o volume vazio, o banco tem duas contas:

- `postgres`, o superusuário, com a senha de `POSTGRES_SENHA_ADMIN`. Só o contêiner `banco` a recebe.
- `POSTGRES_USER`, usado pelo portal. É dono do banco `POSTGRES_DB`, mas não é superusuário nem cria bancos ou usuários. Quem o cria é `docker/banco/criar-usuario.sql`. Nem o usuário nem o banco podem se chamar `postgres`.

**Volumes criados antes dessa separação precisam ser recriados.** O script só roda em volume novo: em um volume antigo o portal continuaria ligado como superusuário. Guarde o que quiser manter e rode `docker compose down -v` (apaga banco e arquivos enviados) antes de subir de novo. O mesmo vale se a primeira subida falhar no meio.

Trocar uma senha no `.env` depois da primeira subida não troca a senha no banco.

## Rodar os testes

Precisa de Python 3.13, da biblioteca Pango (no Debian e no Ubuntu, `libpango-1.0-0`, `libpangoft2-1.0-0` e `libharfbuzz-subset0`) e de um PostgreSQL 18 ao alcance, com um usuário que possa criar bancos.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
```

Defina no terminal `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST` (por exemplo `127.0.0.1`), `POSTGRES_PORT` e `DJANGO_SECRET_KEY`. Depois:

```sh
pytest
ruff check .
ruff format --check .
python manage.py makemigrations --check --dry-run
```

## Páginas públicas

- Página nova: estenda `interna.html`, que traz cabeçalho, faixa de título e rodapé, e preencha `migalhas`, `titulo_pagina`, `intro` (opcional) e `publico`. Os estilos estão em `frontend/src/site.css`.
- Seção nova no menu: acrescente em `templates/_menu.html`. Vale para o computador, o celular e o rodapé.
- Os desenhos saem de `frontend/gerar-desenhos.mjs`. Se mudar um, rode `node gerar-desenhos.mjs` em `frontend/` (Node 22.18 ou mais novo) e envie o resultado junto.

## CSS e fontes fora do Docker

Precisa de Node 22.

```sh
cd frontend
npm ci
npm run build
```

As cores e fontes vêm de `src/styles/tema.css`. O que for gerado fica em `frontend/dist/`, fora do git. Rode de novo depois de mudar classes nos templates.
