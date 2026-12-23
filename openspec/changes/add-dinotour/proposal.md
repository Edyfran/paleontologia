# Proposal

## Why

O Dinotour passa a fazer parte do portal, com sítios e mídias cadastrados pelo painel em vez de fixos.

## What Changes

- Sítios com vários vídeos 360, fotos 360 e fotos normais.
- Conferência da metadata 360 no envio.
- Vídeos em 8K, já convertidos por quem envia.

## Capabilities

### New Capabilities

- `dinotour`: sítios, mídias 360 e envio de arquivos

### Modified Capabilities

Nenhuma.

## Impact

Depende de `add-login-permissoes`. O login e o painel antigos em Flask deixam de existir. O portal não converte vídeo: a Sectis envia o arquivo pronto, e a conversão dela precisa preservar a metadata 360, senão o envio é recusado.

## Pendente

- Banda do servidor. Com 8K a 80 Mbps (taxa suposta), 20 pessoas ao mesmo tempo pedem cerca de 1,6 Gbps.
- O que fazer com o Dinotour antigo depois da troca.
- São 26 sítios no banco atual e 32 no plano.

## Escolhas de projeto, abertas a mudança

- Versões 4K e leve opcionais, com 8K só por escolha de quem assiste (coordenador, 2026-12-23). O usuário decidiu o 8K e ainda não respondeu sobre as menores.
- Título obrigatório em cada mídia, que serve de texto para quem não enxerga.
- Limite de 2 GiB por vídeo.

## Sugestões sem resposta

- Escolher a ordem das mídias e uma capa por sítio. Por enquanto valem a ordem de envio e a primeira foto.
- Desligar o Dinotour antigo e redirecionar o endereço quando o portal entrar no ar.
