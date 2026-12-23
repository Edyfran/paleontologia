#!/bin/sh
# Subida do contêiner web: atualiza o banco, junta os estáticos e serve o portal.
set -eu

python manage.py migrate --noinput
python manage.py collectstatic --noinput --clear

# Envios que ficaram pela metade se o contêiner parou no meio.
rm -rf media/temporarios
mkdir media/temporarios

exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers "${GUNICORN_WORKERS:-3}" \
  --threads 4 \
  --access-logfile - \
  --no-control-socket
