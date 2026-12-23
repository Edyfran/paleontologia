# Proposal

## Why

O portal em Django herdou só as cores e as fontes do site em Astro. O layout dele foi mantido como modelo e ainda falta trazer.

## What Changes

- Barra do topo igual à do site em Astro: marca, escolha de idioma e botão "Menu", fixa no topo.
- Rodapé em todas as páginas públicas.
- Página inicial com a abertura ilustrada e as seções em faixas de rocha.
- Páginas internas com faixa de título, cartões com borda e sombra e botões arredondados.

## Capabilities

### New Capabilities

- `visual-site`: cabeçalho, rodapé, página inicial e aparência das páginas públicas

### Modified Capabilities

Nenhuma.

## Impact

Só páginas públicas. O painel não muda. As páginas do Dinotour e do catálogo recebem apenas o cabeçalho e o rodapé: as do Dinotour são refeitas na issue 32, e as do catálogo seguem o PDF dele.

## Diferenças em relação ao site em Astro

- A página inicial não mostra "Últimas ações": o portal não tem página que misture as áreas (`add-acoes`). No lugar, há um cartão por área.
- O rodapé não diz que o site nunca mostra a localização dos sítios, porque as coordenadas passaram a ser públicas.
- O rodapé mostra as seis logos do catálogo de artesãos, por pedido de 2026-12-23, no lugar dos nomes com "logo provisório".
- As contas de Instagram dos grupos da UFPB e da UFCG vieram do site em Astro. O formulário de contato, que não existe no portal, não veio.
- Ficam de fora as partes que ainda não existem no portal: subprojetos, agenda, "o que vem por aí" e contato.

## Pendente

- Traduzir o portal. `/en/` e `/es/` só dizem que a versão ainda não está pronta, como no site em Astro, mas sem prometer data.
- Quais páginas institucionais serão refeitas: sobre, subprojetos, equipe, parceiros, agenda, cursos e contato.
