# Proposal

## Why

O Dinotour passa a fazer parte do portal, com sítios e mídias cadastrados pelo painel em vez de fixos.

## What Changes

- Sítios com vários vídeos 360, fotos 360 e fotos normais.
- Conferência da metadata 360 no envio.
- Vídeos em 8K, já convertidos por quem envia.
- Segunda etapa (issue #32), a partir do código do Dinotour original (https://github.com/IntegraMaker/dinotour), adaptando só o necessário: mapa como tela inicial, cartão do sítio no mapa, realidade virtual nas fotos 360, cadastro em uma tela e importação dos 26 sítios. O login, o painel em Flask, a página de modelos 3D e os vídeos do YouTube do original não vêm.

## Capabilities

### New Capabilities

- `dinotour`: sítios, mídias 360 e envio de arquivos

### Modified Capabilities

Nenhuma.

## Impact

Depende de `add-login-permissoes`. O login e o painel antigos em Flask deixam de existir. O portal não converte vídeo: a Sectis envia o arquivo pronto, e a conversão dela precisa preservar a metadata 360, senão o envio é recusado.

## Pendente

- Nomes de sítios sem acento no original, para uma pessoa conferir.
- Fotos importadas a rever antes de o portal ir ao ar. A da Passagem das Pedras traz o nome de um autor no arquivo e pode precisar de autorização. Por decisão do usuário, o Dinotour não mostra crédito de foto por enquanto.
- Banda do servidor. Com 8K a 80 Mbps (taxa suposta), 20 pessoas ao mesmo tempo pedem cerca de 1,6 Gbps.
- O que fazer com o Dinotour antigo depois da troca.
- São 26 sítios no banco atual, que serão importados, e 32 no plano. Faltam 6.

## Escolhas de projeto, abertas a mudança

- O desenho do mapa vem do OpenTopoMap, como no original. **Decidido pelo usuário em 2026-12-23**, sabendo que o serviço recebe o endereço de rede de cada visitante. Trocar é mudar `PORTAL_MAPA_URL`.
- Título obrigatório em cada mídia, que serve de texto para quem não enxerga.
- Limite de 2 GiB por vídeo.

## Sugestões sem resposta

- Escolher a ordem das mídias e uma capa por sítio. Por enquanto valem a ordem de envio e a primeira foto.
- Desligar o Dinotour antigo e redirecionar o endereço quando o portal entrar no ar.
