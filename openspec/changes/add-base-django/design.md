# Design

## Context

O repositório tem um site em Astro na raiz, com `src/`, `public/` e `package.json`. Ele continua funcionando.

## Goals / Non-Goals

**Goals:** nomes e estrutura que os testes e o código usam em comum.

**Non-Goals:** telas de login, papéis e publicação no servidor.

## Decisions

- **Django 5.2 LTS** com Python 3.13. É a versão com suporte longo, e o portal será mantido por outra equipe depois da entrega.
- **Estrutura:** `manage.py` e `config/` (configuração, `config.settings`) na raiz, um app por área, `templates/` e `tests/` na raiz.
- **App `contas` com usuário próprio** (`contas.Usuario`, herdeiro de `AbstractUser`) desde a primeira migração. Trocar o modelo de usuário depois que há dados é difícil.
- **Variáveis de ambiente:** `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` (só `1` liga), `DJANGO_ALLOWED_HOSTS` e `DJANGO_CSRF_TRUSTED_ORIGINS` (separados por vírgula), `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST` e `POSTGRES_PORT`. As obrigatórias não têm valor padrão, com exceção de host (`banco`) e porta (`5432`).
- **Usuário do banco:** no Compose, a imagem cria o superusuário `postgres` com a senha de `POSTGRES_SENHA_ADMIN`, que só o serviço `banco` recebe. Um script de inicialização em `docker/banco/` cria o usuário `POSTGRES_USER` e o banco `POSTGRES_DB`, do qual ele é dono. O script só roda em volume novo.
- **Endereços:** `/` para a página inicial e `/saude/` para a verificação de saúde.
- **Contêineres:** serviços `banco`, `web` e `nginx` no `compose.yaml`. Só o `nginx` publica porta.
- **Tailwind com daisyUI e HTMX** ficam em `frontend/`, com `package.json` próprio, e são montados na construção da imagem. Nada vem de CDN.

## Risks / Trade-offs

- Dois `package.json` no repositório até o site em Astro sair.
