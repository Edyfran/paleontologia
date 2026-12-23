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

Ficam em `media/portfolios/` (no Docker, no volume `enviados`), com nome sorteado. O servidor regrava cada imagem em JPEG, com no máximo 2000 px e sem metadados (a localização do celular some); o original não é guardado. O Nginx não publica a pasta: quem entrega é `/painel/imagens/<id>/`, que confere a permissão. Arquivo que não está no conteúdo aprovado nem em um envio pendente é apagado.

Se um processo morrer no meio de um envio, pode sobrar arquivo. Este comando apaga as sobras com mais de um dia. **Agende-o no servidor de hora em hora**, por causa das fotos das ações:

```sh
docker compose exec -T web python manage.py apagar_arquivos_sobrando
```

## Modelos 3D

O STL enviado (até 100 MB) e a versão leve (até 100 mil triângulos) ficam em `media/modelos/`, no mesmo volume das imagens. O servidor converte um modelo por vez, em um processo separado, que no pior caso usa cerca de 2 GB de memória: reserve essa folga no servidor. O comando acima apaga também as sobras desta pasta.

## Fotos das ações e borrão de rostos

A foto enviada é regravada como as outras imagens (até 2000 px, sem metadados) e os rostos são procurados no próprio servidor, com o modelo YuNet pelo OpenCV (`opencv-python-headless`). O modelo e a licença dele (MIT) ficam em `acoes/modelo/`. Nada é enviado a outro serviço. A detecção roda em um processo separado, uma por vez em cada processo do portal, sem as variáveis de ambiente dele e com limite de tempo, CPU e memória. Se ela falhar, a foto é recusada. **A detecção erra**: quem publica confere cada foto e cobre com o pincel o que faltou.

- `media/acoes/`: fotos confirmadas, já borradas. O Nginx as entrega por `/_enviados/acoes/`, depois que o Django confere que a ação está publicada.
- `media/acoes-rascunho/`: fotos **sem borrão**, esperando a confirmação por no máximo 24 horas. O Nginx não as alcança. **Deixe esta pasta, e também `media/temporarios/` (onde passam os envios), fora das cópias de segurança.** No Docker elas estão no volume `enviados`.

Foto sem confirmação é apagada depois de 24 horas quando alguém abre `/painel/acoes/` ou envia fotos, e pelo comando `apagar_arquivos_sobrando`. O arquivo que sobrar de uma falha, sem linha no banco, sai com uma hora, nos mesmos momentos. Como o portal pode passar dias sem que ninguém faça isso, **o comando precisa rodar de hora em hora**.

## Turismo

Só quem administra a seção de turismo cadastra locais. Ocultar as coordenadas tira o dado das respostas do portal, mas ele continua no banco e nas cópias de segurança, e quem o viu enquanto era público continua com ele.

## Usuários do banco

Na primeira subida, com o volume vazio, o banco tem duas contas:

- `postgres`, o superusuário, com a senha de `POSTGRES_SENHA_ADMIN`. Só o contêiner `banco` a recebe.
- `POSTGRES_USER`, usado pelo portal. É dono do banco `POSTGRES_DB`, mas não é superusuário nem cria bancos ou usuários. Quem o cria é `docker/banco/criar-usuario.sql`. Nem o usuário nem o banco podem se chamar `postgres`.

**Volumes criados antes dessa separação precisam ser recriados.** O script só roda em volume novo: em um volume antigo o portal continuaria ligado como superusuário. Guarde o que quiser manter e rode `docker compose down -v` (apaga banco e arquivos enviados) antes de subir de novo. O mesmo vale se a primeira subida falhar no meio.

Trocar uma senha no `.env` depois da primeira subida não troca a senha no banco.

## Rodar os testes

Precisa de Python 3.13 e de um PostgreSQL 18 ao alcance, com um usuário que possa criar bancos.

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

## CSS e fontes fora do Docker

Precisa de Node 22.

```sh
cd frontend
npm ci
npm run build
```

As cores e fontes vêm de `src/styles/tema.css`. O que for gerado fica em `frontend/dist/`, fora do git. Rode de novo depois de mudar classes nos templates.
