# Portal da Bacia do Rio do Peixe

Portal do projeto **Pesquisa e Preservação do Patrimônio Geopaleontológico e Arqueológico da Bacia do Rio do Peixe, Paraíba**, financiado pela SECTIES-PB, com equipes da UFPB, do IF Sertão PB e da UFCG.

O conteúdo é cadastrado por um painel, sem mexer em código.

| Área | O que tem | Endereço |
| --- | --- | --- |
| Artesanato | artesãos por categoria e o catálogo em PDF | `/artesanato/` |
| Turismo | locais, roteiros e guias | `/turismo/` |
| Dinotour | sítios no mapa, com fotos e vídeos de 360 graus | `/dinotour/` |
| Modelos 3D | peças para ver no navegador, baixar e imprimir | `/modelos-3d/` |
| Ações | o que o reflorestamento e a educação já fizeram | `/acoes/` |

**O portal ainda não está pronto para a internet.** Falta o HTTPS, e ele só abre no computador onde roda.

## Subir o portal

Você precisa do [Docker](https://docs.docker.com/get-started/get-docker/) aberto, do [Git](https://git-scm.com/downloads) e de um terminal (no Windows, o Git Bash, que vem com o Git).

1. Baixe o código:

   ```sh
   git clone -b portal-django https://github.com/Edyfran/paleontologia.git
   cd paleontologia
   ```

2. Crie o arquivo de configuração:

   ```sh
   cp .env.exemplo .env
   ```

3. Abra o `.env` em um editor de texto e preencha as cinco primeiras linhas. Sorteie um valor para cada senha e para a chave com `openssl rand -hex 32`.

   | Linha | O que pôr |
   | --- | --- |
   | `DJANGO_SECRET_KEY` | um valor sorteado |
   | `POSTGRES_DB` | um nome para o banco, como `portal` |
   | `POSTGRES_USER` | um nome para o usuário do banco, como `portal` (não pode ser `postgres`) |
   | `POSTGRES_PASSWORD` | outro valor sorteado |
   | `POSTGRES_SENHA_ADMIN` | mais um valor sorteado, diferente dos outros |

   O `.env` tem senhas: não o envie a ninguém nem o ponha no repositório.

4. Suba o portal. A primeira vez leva alguns minutos:

   ```sh
   docker compose up --build -d
   ```

5. Abra <http://localhost:8080>.

Para parar, `docker compose down`: os dados continuam guardados. **`docker compose down -v` apaga tudo**, inclusive as fotos enviadas.

Se algo der errado, `docker compose ps` mostra o que não subiu, e `docker compose logs web` diz por quê.

### Atualizar

```sh
git pull
docker compose up --build -d
```

## Criar o primeiro administrador

O portal começa sem nenhuma conta e sem senha padrão. Este comando pergunta o nome de usuário, o e-mail (pode ficar vazio) e a senha, duas vezes:

```sh
docker compose exec web python manage.py createsuperuser
```

Enquanto você digita a senha, nada aparece na tela. É assim mesmo.

Depois entre em <http://localhost:8080/entrar/>. As outras pessoas são cadastradas pelo painel.

### Ver o portal com conteúdo

Um comando preenche todas as áreas com dados inventados e cria contas de teste. Use só em um portal de teste: veja [Dados fictícios](docs/desenvolvimento.md#dados-fictícios-para-testar).

## Usar o painel

Este guia é para quem alimenta o conteúdo. Entre em `/entrar/` com o nome de usuário e a senha que recebeu. Na primeira vez, o portal pede para trocar a senha. O menu mostra só o que a sua conta pode fazer.

### Quem faz o quê

| Papel | O que pode |
| --- | --- |
| Administrador do portal | tudo, em todas as áreas |
| Administrador de seção | cuida da seção dele: Artesãos, Turismo, Dinotour, Reflorestamento, Educação ou Biblioteca 3D. Só o administrador do portal cria outro administrador |
| Artesão | os próprios dados e portfólios, com aprovação |
| Guia | os próprios dados e roteiros, com aprovação |

O administrador do portal também pode liberar para uma pessoa, em **Permissões**, só os modelos 3D ou os números do infográfico. Quem administra o Reflorestamento também precisa dessa permissão para mudar os números.

### O que vai ao ar na hora e o que espera aprovação

- **Espera aprovação:** tudo o que o artesão ou o guia envia. O site continua com a versão anterior até alguém aprovar. Duas coisas valem na hora: tirar o próprio endereço do site e marcar "Eu faço" em um roteiro.
- **Vai ao ar na hora:** locais, sítios do Dinotour e modelos 3D.
- **Vai ao ar quando você publica:** as ações. Depois disso, texto alterado e foto conferida entram no site na hora.

### Antes de publicar uma foto

- **Rosto de criança não pode aparecer.** Só a área de ações borra rostos. Nas outras, escolha outra foto.
- Publique só o que tem autorização de quem fez a foto e de quem aparece nela.
- As fotos perdem a localização gravada pelo celular. **Os vídeos do Dinotour não**: vão ao ar como foram enviados.

### Tarefas

**Cadastrar uma pessoa.** Em **Pessoas**, "Cadastrar pessoa". Escolha o papel, a seção e uma senha provisória, e passe a senha a ela. Se a pessoa já tem conta, use "Dar outro papel". Quem esqueceu a senha recebe outra em "Redefinir senha".

**Aprovar um envio.** Em **Aprovações**, compare "Agora" com "Proposto" e escolha "Aprovar" ou "Recusar". O portal não avisa a pessoa: se recusar, conte a ela o motivo.

**Montar o catálogo de artesanato.** Primeiro crie as **Categorias**. Depois cadastre os artesãos em **Pessoas**. Cada artesão preenche "Meu perfil de artesão" e cria, em **Meus portfólios**, um portfólio por categoria, com a foto dele e até 3 fotos de produtos. O telefone, o WhatsApp, o e-mail, a cidade e as redes ficam públicos. O endereço só aparece se ele marcar a opção. O PDF se refaz sozinho depois da aprovação.

**Cadastrar um local de turismo.** Em **Locais**, "Novo local". Copie as coordenadas do Google Maps. Elas são públicas, a não ser que você marque a opção de ocultar. Se o local for um sítio do Dinotour, ligue os dois.

**Criar um roteiro.** O guia primeiro preenche "Meu perfil de guia": a foto, que é opcional, o telefone e as redes dele ficam públicos. É ele quem cria, em **Roteiros**, com 2 a 20 locais já cadastrados, na ordem da visita. Qualquer guia pode marcar "Eu faço" em um roteiro publicado.

**Cadastrar um sítio no Dinotour.** Em **Dinotour**, preencha "Adicionar novo sítio". As coordenadas são públicas, a não ser que você marque a opção de ocultar. A foto e a foto 360 são opcionais. Para enviar vídeos e mais fotos, toque em "Editar" na tabela. O vídeo precisa ser MP4 em 360 graus, com a metadata 360, de até 2 GB. Deixe a página aberta até o envio terminar.

**Publicar uma ação.** Em **Ações**, "Nova ação". Ela começa fora do site. Envie até 3 fotos por vez e confira os rostos de cada uma: os que o portal achou já vêm marcados para borrar, e o pincel cobre os que faltaram. **O portal erra**, então olhe a foto inteira. Depois toque em "Publicar". Foto sem conferir não aparece no site e é apagada depois de 24 horas.

**Mudar os números do reflorestamento.** Em **Infográfico**, até 8 números com rótulo.

**Cadastrar um modelo 3D.** Em **Modelos 3D**, "Novo modelo". Aceita STL de até 100 MB. Diga quem fez e qual é a licença: só entra modelo que pode ser redistribuído.

**Saber quem mudou o quê.** Em **Registros**, para administradores. Cada um vê a própria seção, e o administrador do portal vê tudo.

## Para quem desenvolve

- [docs/desenvolvimento.md](docs/desenvolvimento.md): testes, comandos, arquivos, limites e o que agendar no servidor.
- [openspec/README.md](openspec/README.md): o que o portal faz e como ele é, parte por parte.
- [openspec/pendencias.md](openspec/pendencias.md): o que está em aberto.
- [CLAUDE.md](CLAUDE.md): regras do projeto, para pessoas e agentes. O trabalho novo parte da `portal-django` e volta para ela por pull request.
- [docs/site-astro.md](docs/site-astro.md): o protótipo em Astro, que ainda está neste repositório como referência de layout.
