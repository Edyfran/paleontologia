# Design

## Context

O portal em Django fica na raiz do repositório, ao lado do site em Astro, que continua funcionando e serviu de modelo de layout.

## Decisions

### Versões

| Parte | Versão |
| --- | --- |
| Python | 3.13 |
| Django | 5.2 LTS, por ser a versão com suporte longo: outra equipe mantém o portal depois da entrega |
| PostgreSQL | 18 |
| Nginx | 1.30 |
| Node, só para montar o visual | 22 |
| Tailwind e daisyUI | 4.3 e 5.8 |
| HTMX | 2.0 |

As versões exatas estão fixadas em `requirements.txt`, `requirements-dev.txt` e `frontend/package.json`. Atualizar uma delas não muda esta especificação.

### Estrutura

- `manage.py` e `config/` na raiz, um app por área, `templates/` e `tests/` na raiz, `docker/` e `frontend/`.
- Apps: `contas` (pessoas e permissões), `aprovacao` (fila), `registro` (log), `paginas` (início e saúde), `catalogo` (artesanato), `turismo`, `dinotour`, `modelos3d`, `acoes` e `exemplos` (dados fictícios).
- `contas.Usuario`, herdeiro de `AbstractUser`, desde a primeira migração. Trocar o modelo de usuário depois que há dados é difícil.
- O admin do Django não é instalado. Tudo é feito pelo painel.
- Português do Brasil e hora de Fortaleza.
- **`config/comum.py`** tem o que as áreas repetem:
  - campo de coordenadas em um texto só, latitude e longitude separadas por vírgula;
  - página de lista: número inválido abre a primeira, e número alto demais, a última;
  - slug livre: até 60 letras do nome e, se já existir, `-2`, `-3` e assim por diante;
  - entrega de arquivo enviado, pelo Nginx ou pelo Django;
  - resposta que o navegador precisa conferir antes de reusar (`no-cache`);
  - nomes dos campos que mudaram, para o log.

### Variáveis de ambiente

Ficam no arquivo `.env`, fora do git. `.env.exemplo` traz os nomes, sem valor.

| Variável | Obrigatória | Uso |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | sim | chave do Django |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | sim | banco e usuário do portal |
| `POSTGRES_SENHA_ADMIN` | sim, no Compose | senha do superusuário do banco; o contêiner `web` não a recebe |
| `POSTGRES_HOST`, `POSTGRES_PORT` | não | padrão `banco` e `5432` |
| `DJANGO_DEBUG` | não | só `1` liga |
| `DJANGO_ALLOWED_HOSTS` | não | separados por vírgula; no Compose, `localhost,127.0.0.1` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | não | separados por vírgula |
| `PORTAL_PORTA` | não | porta na máquina, padrão `8080` |
| `PORTAL_NGINX_ENTREGA` | não | `1` põe o Nginx para entregar os arquivos; o Compose já liga |
| `PORTAL_EXEMPLOS` | não | `1` libera os dados fictícios, só em portal de teste |
| `GUNICORN_WORKERS` | não | processos do portal, padrão 3 |

### Contêineres

- **`banco`:** a imagem cria só o superusuário `postgres`. `docker/banco/criar-usuario.sql` cria o usuário e o banco do portal, do qual ele é dono. Só roda em volume novo.
- **`web`:** montado em duas etapas, a primeira com Node para o CSS e o JavaScript, e a segunda com Python e a biblioteca Pango, para o PDF. Roda com um usuário sem privilégios, que só grava em `media/` e `staticfiles/`. Ao subir: aplica as migrações, junta os estáticos, esvazia `media/temporarios/` e inicia o Gunicorn com 4 linhas por processo.
- **`nginx`:** o único com porta, e só na própria máquina (`127.0.0.1`) enquanto não houver HTTPS. Lê os enviados sem poder gravar.
- Três volumes: banco, estáticos e enviados. Cada serviço tem verificação de saúde e espera o anterior.

### Nginx

- `/static/` sai direto. `/media/` **não é publicada**: um arquivo pode estar esperando aprovação ou borrão.
- **Entrega:** o Django confere o pedido e responde com `X-Accel-Redirect` para `/_enviados/<pasta>/`, endereço interno. Pastas alcançáveis: `modelos`, `acoes`, `dinotour`, `portfolios`, `guias` e `catalogo`. As outras não têm caminho nenhum.
- **Limites por endereço de rede:** 60 pedidos por minuto nas telas de envio, com folga de 20; 5 envios ao mesmo tempo; 40 downloads ao mesmo tempo de modelos e PDF, e 40 do Dinotour. Acima disso, responde 429.
- **Tamanho do corpo:** portfólio 42 MB; equipe e realizadores 11 MB; perfil 11 MB; ações 32 MB; modelos 110 MB; Dinotour 41 MB; cada parte de vídeo 9 MB. No resto, 1 MB, o padrão do Nginx.
- As imagens que o painel mostra não contam nesses limites.
- `X-Real-IP` é sempre regravado com o endereço de quem conectou. O bloqueio de senhas depende dele.

### Imagens enviadas

Uma regra só, usada pelo catálogo, pelo perfil do guia, pelas ações e pelo Dinotour (`catalogo/imagens.py`):

- JPEG, PNG ou WebP, até 10 MB; até 60 megapixels em JPEG e 25 nos outros; sem animação.
- É regravada em JPEG, qualidade 85, com até 2000 px no lado maior e sem metadados. A localização do celular some. O original não é guardado.
- A foto 360 é JPEG, até 40 MB e 80 megapixels, com a metadata de 360 graus. Fica com até 6000 px de largura.
- A conversão roda em outro processo, sem as variáveis do portal, com limite de tempo (8 segundos, ou 15 na 360) e de memória (1 GB). Uma por vez em cada processo do portal. Quem espera mais de 20 segundos recebe o aviso de servidor ocupado.
- Nome no disco sorteado. O nome enviado não é guardado.

### Pastas de `media/` e cópias de segurança

| Pasta | O que tem | Na cópia de segurança |
| --- | --- | --- |
| `portfolios/`, `guias/`, `modelos/`, `acoes/`, `dinotour/`, `catalogo-creditos/` | arquivos publicados ou à espera de aprovação | sim |
| `catalogo/` | PDFs prontos | dispensável, são refeitos |
| `acoes-rascunho/` | fotos **sem borrão** | **nunca** |
| `temporarios/` | envios em andamento, que podem ser fotos sem borrão | **nunca** |
| `dinotour-envios/` | vídeos pela metade | dispensável |

### Comandos

Rodam com `python manage.py <comando>` dentro do contêiner `web`.

| Comando | O que faz | Quando |
| --- | --- | --- |
| `createsuperuser` | cria o primeiro administrador do portal | uma vez, na instalação |
| `carregar_realizadores` | cadastra as instituições do catálogo | uma vez, na instalação |
| `apagar_arquivos_sobrando` | apaga arquivo sem dono, foto de ação não confirmada e envio parado | **agendar de hora em hora** |
| `apagar_registros_antigos` | apaga o log com mais de 366 dias | **agendar uma vez por dia** |
| `gerar_catalogos` | refaz os PDFs desatualizados | sozinho; à mão, se precisar |
| `carregar_exemplos` e `apagar_exemplos` | dados fictícios | só em portal de teste; apagar antes de publicar |

O agendamento é passo da instalação no servidor, e ainda não está feito.

### Visual e JavaScript

- `npm run build` em `frontend/` gera `css/portal.css`, as fontes, o HTMX e quatro arquivos: `visualizador.js` (modelos 3D), `borrao.js` (ações), `panorama.js` e `envio.js` (Dinotour). Cada um é carregado só na tela que usa. Nada vem de CDN.
- **HTMX:** o molde `base.html` não o carrega. A tela que usar um atributo `hx-` põe `js/htmx.min.js` no próprio bloco `scripts`. Em 2026-12-23 nenhuma tela usa, e todas são HTML comum.
- O build lê `src/styles/tema.css`, e os desenhos saem de `src/lib/desenhos.ts` e `public/icones/pegada.webp`. **Os três são do site em Astro.** Para tirar o Astro do repositório, mude esses arquivos de lugar antes.

### Segurança das respostas

`nosniff`, `Referrer-Policy: same-origin` e proibição de abrir o portal dentro de outro site. O painel sai sem cache. Formulários têm proteção CSRF, e nada muda por GET.

### Verificação automática

O GitHub Actions roda a cada PR para a `portal-django`:

1. estilo e formatação (`ruff`), migrações em dia e todos os testes, com um PostgreSQL de verdade e senha sorteada;
2. os três contêineres com um banco novo, a página inicial pelo Nginx e a conferência de que o usuário do banco não tem superpoderes.

### Endereços

`/` e `/saude/`, que responde "ok" ou "indisponível" em texto. Os outros estão no design de cada área.

## Risks / Trade-offs

- Dois `package.json` no repositório até o site em Astro sair.
- Sem HTTPS, o portal não pode ir para a internet. Domínio, HTTPS e publicação ficam para uma mudança própria.
- Se outro proxy entrar na frente do Nginx, ele precisa ser configurado para ler o endereço original do visitante.
