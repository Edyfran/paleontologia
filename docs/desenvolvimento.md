# Desenvolvimento do portal (Django)

## Subir com Docker

1. Copie `.env.exemplo` para `.env` e preencha as obrigatórias. Para sortear a chave e a senha, rode `openssl rand -hex 32` uma vez para cada.
2. Rode `docker compose up --build -d`.
3. Abra <http://localhost:8080>. `/saude/` responde 200 quando o banco está no ar.
4. Para parar: `docker compose down`. Os dados ficam nos volumes (`down -v` apaga).

Para acessar por outro endereço, liste-o em `DJANGO_ALLOWED_HOSTS`. A porta muda em `PORTAL_PORTA`.

O portal ainda responde só por HTTP. Não publique na internet antes da mudança que trata do HTTPS.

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
