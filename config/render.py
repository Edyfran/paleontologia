"""O que o Nginx faria, para o portal de teste do Render, que não tem Nginx."""

from django.http import HttpResponse

MB = 1024 * 1024
# Os mesmos limites de docker/nginx.conf: o do painel é o do maior envio, o STL.
LIMITE = 1 * MB
LIMITE_DO_PAINEL = 110 * MB


class SemNginx:
    """Recusa o corpo grande demais antes de alguém o ler e afasta os buscadores."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        no_painel = request.path_info.startswith("/painel/")
        try:
            tamanho = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            tamanho = 0  # O Django também lê como corpo vazio.
        if tamanho > (LIMITE_DO_PAINEL if no_painel else LIMITE):
            resposta = HttpResponse("O envio é grande demais.", status=413)
        else:
            resposta = self.get_response(request)
        resposta["X-Robots-Tag"] = "noindex"
        return resposta
