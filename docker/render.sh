#!/bin/sh
# Subida do portal de TESTE no Render (render.yaml). Apaga tudo e recomeça: o
# disco do plano grátis some quando o serviço dorme, e o banco não.
set -eu

export DJANGO_ALLOWED_HOSTS="$RENDER_EXTERNAL_HOSTNAME"
export DJANGO_CSRF_TRUSTED_ORIGINS="https://$RENDER_EXTERNAL_HOSTNAME"

python manage.py recomecar_do_zero
python manage.py migrate --noinput
python manage.py collectstatic --noinput --clear
# O banco recomeçou: nenhum arquivo enviado antes tem dono.
rm -rf media/*
mkdir media/temporarios

# Ao mesmo tempo que o portal, para ele abrir logo. A senha das contas de teste
# sai no log do serviço.
(python manage.py carregar_realizadores || echo "Os realizadores não foram carregados."
python manage.py carregar_exemplos || echo "Os exemplos não foram carregados.") &

# Um processo só: a memória do plano grátis é de 512 MB.
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-10000}" \
  --workers 1 \
  --threads 4 \
  --timeout 120 \
  --access-logfile - \
  --no-control-socket
