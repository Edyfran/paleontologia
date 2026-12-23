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

- Confirmar as coordenadas públicas. A regra RNF06 de `docs/planejamento-site.md` só permite mostrar coordenadas de geossítios abertos à visitação. Não publicar coordenadas antes dessa confirmação.
- Banda do servidor. Com 8K a 80 Mbps (taxa suposta), 20 pessoas ao mesmo tempo pedem cerca de 1,6 Gbps.
- Se só houver 8K, celular ou computador que não toque 8K fica sem vídeo. Falta decidir as versões menores.
- O que fazer com o Dinotour antigo depois da troca.
- São 26 sítios no banco atual e 32 no plano.

## Sugestões sem resposta

- Ter também 4K e uma versão leve de cada vídeo. O player abre na mais leve adequada ao aparelho, e 8K fica por escolha de quem assiste.
- Título, ordem e uma capa por sítio.
- Desligar o Dinotour antigo e redirecionar o endereço quando o portal entrar no ar.
