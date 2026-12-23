"""Healthcheck do contêiner web: pede /saude/ com um endereço aceito pelo Django."""

import os
import urllib.request

host = os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")[0].strip()
# "*" e ".dominio" são curingas, não valem como cabeçalho Host.
host = "localhost" if host in ("", "*") else host.lstrip(".")

pedido = urllib.request.Request("http://127.0.0.1:8000/saude/", headers={"Host": host})
urllib.request.urlopen(pedido, timeout=8)
