# Etapa 1: monta o CSS, as fontes, o HTMX e o JavaScript das telas.
FROM node:22-alpine AS frente
WORKDIR /montagem/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
COPY templates ../templates
COPY src/styles/tema.css ../src/styles/tema.css
RUN npm run build

# Etapa 2: o portal.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
# O Pango, com que o WeasyPrint monta os PDFs do catálogo.
RUN apt-get update \
  && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
  && rm -rf /var/lib/apt/lists/*
# O usuário do portal não tem HOME, e o fontconfig quer onde guardar o cache.
ENV XDG_CACHE_HOME=/tmp/cache
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --system --uid 10001 --no-create-home portal

COPY manage.py ./
COPY config config
COPY contas contas
COPY aprovacao aprovacao
COPY paginas paginas
COPY registro registro
COPY catalogo catalogo
COPY modelos3d modelos3d
COPY turismo turismo
COPY acoes acoes
COPY dinotour dinotour
COPY exemplos exemplos
COPY templates templates
COPY docker docker
COPY --from=frente /montagem/frontend/dist frontend/dist

# Só estas pastas são graváveis. Os volumes herdam o dono na primeira subida.
RUN mkdir media staticfiles && chown portal media staticfiles
USER portal
EXPOSE 8000
CMD ["sh", "docker/entrada.sh"]
