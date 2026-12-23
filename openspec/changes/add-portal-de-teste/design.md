# Design

## Por que um serviço só

O plano grátis do Render não roda o Compose. O serviço usa o mesmo `Dockerfile`, com outro comando de subida.

## Subida (`docker/render.sh`)

1. Aceita o endereço que o Render informa em `RENDER_EXTERNAL_HOSTNAME`.
2. `recomecar_do_zero`, `migrate` e `collectstatic`.
3. Inicia o Gunicorn na porta de `PORT`, com um processo, e carrega ao mesmo tempo os realizadores do catálogo e, depois, os exemplos. O portal abre antes de o conteúdo aparecer.

## Por que apagar tudo a cada subida

O disco do plano grátis some quando o serviço dorme, depois de 15 minutos sem visita, e o banco não. Sem apagar o banco, ele citaria imagens que não existem mais.

## Variáveis

| Variável | Uso |
| --- | --- |
| `PORTAL_RENDER` | `1` liga o que o Nginx faria: `/static/`, com o WhiteNoise, e o limite dos envios (1 MB fora do painel, 110 MB dentro). Também liga `noindex` e os cookies só por HTTPS |
| `PORTAL_DESCARTAVEL` | `1` deixa `recomecar_do_zero` apagar o banco inteiro |

Nenhuma das duas existe no Compose. `PORTAL_DESCARTAVEL` é separada de `PORTAL_EXEMPLOS` porque um portal com exemplos pode também ter conteúdo de verdade.

## Memória, medida com 512 MB e 0,1 CPU em outra máquina

| Uso | Pico |
| --- | --- |
| Portal parado, com um processo | 109 MB |
| Foto de 12 megapixels | 275 MB |
| Procurar rostos em uma foto | 461 MB |
| Foto 360 de 29 megapixels | 499 MB |
| STL de 25 MB | 326 MB |
| STL de 95 MB | não coube: a conversão foi encerrada e o portal continuou no ar |

Os picos incluem cerca de 60 MB do programa de medição.

## Riscos

- O banco grátis vence 30 dias depois de criado.
- Sem Nginx, não há limite de pedidos por minuto, e o `X-Real-IP` vem de quem pede. O limite de 30 erros por conta continua valendo, e alguém pode usá-lo para trancar uma conta de teste por 15 minutos.
- Quem trocar os `POSTGRES_*` do serviço por um banco de verdade perde esse banco na subida seguinte.
- Qualquer pessoa com o endereço vê o portal de teste. Por isso, nada de verdade entra nele.
