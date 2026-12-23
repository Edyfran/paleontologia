# Design

## Modelos de página

- `publico.html` traz cabeçalho, aviso de construção e rodapé. Quem o estende direto, como a página inicial e o catálogo de artesãos, mantém o próprio miolo.
- `interna.html` estende `publico.html` e acrescenta a faixa de título. Blocos: `migalhas`, `titulo_pagina`, `intro` e `publico`.
- Os botões do daisyUI só ganham o formato do site dentro de `.visual-site`, que `interna.html` e a página inicial aplicam. Assim o painel e o catálogo não mudam.

## Menu

- Itens em um arquivo só, `_menu.html`, usado no computador, no celular e no rodapé.
- Abaixo de 1360 px (85rem, a mesma medida do site em Astro) o menu é um `<details>`: abre sem JavaScript, com o dedo ou o teclado.
- São dois `<nav>` com nomes diferentes. O CSS esconde um deles conforme a largura.
- A seção aberta leva `aria-current`: `page` na página do próprio link e `true` nas outras da seção.

## Idioma

- `_idiomas.html` é um grupo (`role="group"`) com os três links, fora dos `<nav>`. Abaixo de 640 px ele vai para dentro do botão "Menu", por falta de espaço.
- O idioma atual leva `aria-current="true"`. O texto visível é a sigla, e o leitor de tela ouve o nome do idioma.
- `/en/` e `/es/` são páginas fixas. O trecho nelas leva o atributo `lang` do idioma.

## Desenhos

- `frontend/gerar-desenhos.mjs` usa as funções do site em Astro (`src/lib/desenhos.ts`) e grava o resultado, que fica no repositório. Roda à mão, só quando um desenho muda. O Docker não precisa dele.
- A abertura e as trilhas são SVG dentro da página, em `templates/desenhos/`, porque as pegadas se movem. As ilustrações dos cartões são arquivos em `paginas/static/paginas/`.
- Todo desenho é decorativo: `aria-hidden="true"` no SVG e `alt=""` na imagem.
- O cartão sem foto usa uma ilustração, escolhida pela área ou pelo tipo do local.

## Cores, fontes e medidas

A paleta, as letras, as medidas e as formas estão em `specs/padrao-visual/design.md`. Só do cabeçalho: até 88rem de largura e 4,5rem de altura.

Divisor de rocha: `clamp(28px, 4.5vw, 64px)` de altura, com a cor da faixa de cima no fundo, o veio, que é uma camada fina, e a cor da faixa de baixo. Na faixa de título, o veio é arenito-escuro.

## Peças do cabeçalho e do rodapé

Botão, cartão, selo, divisor, faixa de título e as outras peças comuns estão em `specs/padrao-visual/design.md`.

- **Faixa de aviso:** ocre, no alto da página, com o texto "Portal em construção: textos e imagens ainda podem mudar." e um ícone de informação, em 0,8125rem. Rola com a página.
- **Barra do topo:** 4,5rem de altura, presa no alto, osso a 92% com desfoque de 10px e linha embaixo. À esquerda, a pegada em um selo folhelho de 2,75rem com cantos de seixo, "Bacia do Rio do Peixe" em 1,45rem e, embaixo, "Patrimônio geopaleontológico e arqueológico" em 0,72rem. À direita, a escolha de idioma, uma pílula com um globo e PT, EN e ES, com o atual em um círculo folhelho.
- **Menu aberto na barra:** os links em peso 650, com fundo arenito ao passar o mouse e uma pegada pequena embaixo do atual.
- **Botão "Menu":** pílula osso-claro de contorno folhelho com três riscos, que viram um X quando aberto. Abre um painel folhelho na largura toda, com borda de 6px ocre embaixo e os links em 2rem na fonte de títulos, cada um com uma pegada à esquerda; o atual fica ocre-claro.
- **Rodapé:** divisor de veio oxido e fundo folhelho. Em três colunas no computador e em uma no celular: a marca, "Pesquisa e Preservação do Patrimônio Geopaleontológico e Arqueológico da Bacia do Rio do Peixe." e "Um projeto financiado pela SECTIES-PB, com equipes da UFPB, do IF Sertão PB e da UFCG."; "Navegue", com as cinco seções em duas colunas; e "Fale com os grupos", com o Instagram da UFPB (`paleoevo.ufpb`) e o da UFCG (`lapezc.ufcg`). Embaixo, depois de uma linha, "Realização e apoio": seis quadros osso-claro com o segundo formato de seixo, em seis colunas no computador, três no tablet e duas no celular, com a logo centralizada em até 5rem de altura.

## Conteúdo da página inicial

| Parte | Fundo | Conteúdo |
|---|---|---|
| Abertura | céu em degradê de `#f6e5c3` a `#eec27f` | Título, "Pesquisa e preservação do patrimônio geopaleontológico e arqueológico da Bacia do Rio do Peixe, na Paraíba. Um projeto da UFPB, do IF Sertão PB e da UFCG, financiado pela SECTIES-PB.", botões "Planeje a sua visita" (turismo) e "Passeie pelo Dinotour", e o cenário |
| Ações do projeto | osso | "O que as equipes andam fazendo, área por área.", botão "Ver as ações" e um cartão largo por área, com o desenho dela em 2 por 1 |
| Explore o Vale de outros jeitos | arenito | "Passeios em 360 graus, fósseis em 3D, o trabalho dos artesãos e os lugares para visitar." e quatro cartões com ícone e seta: Dinotour, Modelos 3D, Artesanato e Roteiros |
| Visite o Vale dos Dinossauros | folhelho | "Veja os lugares para conhecer em Sousa e na região, como chegar e quem pode acompanhar você.", botão "Ver os locais para visitar" e uma trilha de oito pegadas à direita |
| Quem faz o projeto | osso | "Três equipes, um projeto financiado pela SECTIES-PB." e um cartão por equipe: UFPB (Subprojeto Ações de Educação Patrimonial e Ambiental), IF Sertão PB (Vale dos Dinossauros de Sousa) e UFCG (LAPEZC) |

Os veios dos divisores são, na ordem: arenito-escuro, ocre, oxido e ocre.

## Telas internas

Abaixo da faixa de título, cada tela segue "Layout das telas" no design da área dela: `turismo`, `modelos-3d` e `acoes`. As que não têm área:

| Tela | Título e introdução | Conteúdo |
|---|---|---|
| Não encontrada | "Página não encontrada"; "O endereço não existe, ou o item foi removido ou substituído." | Botões "Ir para o início" e "Ir para o painel" |
| `/en/` e `/es/` | sem faixa de título | Trilha de cinco pegadas, o aviso centralizado e um botão para a versão em português |

## Desenhos do cenário

A pegada (`pegada.webp`) e as logos são imagens prontas e acompanham o projeto. O resto é calculado:

- **Sorteio:** números de 0 a 1 do gerador mulberry32, com a semente dada.
- **Onda** (largura, y, amplitude, semente, trechos): começa em `y + (r − 0,5) × amplitude`. Cada trecho é uma curva quadrática até o próximo x, com o ponto de controle no meio, em `y + (r − 0,5) × 2 × amplitude`, e o fim em `y + (r − 0,5) × amplitude`.
- **Trilha** (início, fim, passos, escala, afastamento): pegadas de 46 unidades espaçadas por igual na reta, uma para cada lado, afastadas dela por afastamento × escala. Apontam para a frente, com 8 graus para fora, e as da direita são espelhadas.
- **Árvore da caatinga** (altura): tronco curvo de 62% da altura, com 4 a 6 galhos em leque e uma copa rala em cada ponta. **Cacto:** coluna de pontas redondas com um ou dois braços em L.

| Desenho | Tamanho | Composição |
|---|---|---|
| Abertura | 1440 × 560, preso embaixo | Sol `#fbefd4` à direita; duas serras de topo plano (`#e2c493`, `#d4b383`); morro `#a7b47c` com 22 árvores e cactos, um cacto a cada cinco; seis camadas a cada 26 unidades a partir de y 262 (`#e6c48d`, `#b9643a`, `#dcb886`, `#9a3b1f`, `#e3c9a0`, `#c9a777`); leito `#dcb886` com seis linhas finas e uma trilha de nove pegadas de (540, 515) a (1010, 384), da escala 2,1 a 0,9 |
| Trilha do Vale | 600 × 420 | Oito pegadas de (40, 380) a (560, 30), escala 1,25 |
| Trilha do título | 400 × 250 | Seis pegadas de (20, 230) a (380, 20), escala 0,9, a 22% |
| Trilha de idioma | 400 × 240 | Cinco pegadas de (30, 200) a (370, 40), escala 1, a 35% |
| Pegadas | 400 × 300 | Areia em degradê com sete linhas, uma trilha de seis pegadas e uma maior apagada |
| Camadas de rocha | 400 × 300 | Oito camadas onduladas em tons de areia e óxido, com uma pegada apagada |
| Caatinga | 400 × 300 | Céu em degradê, sol, serra, morro verde, seis árvores e um cacto |
| Escola | 400 × 300 | Quadro verde de moldura arenito-escuro com cinco pegadas, um risco de giz e a mesa escura |

## Movimento

Só CSS, dentro de `prefers-reduced-motion: no-preference`. Sem suporte do navegador, a cena fica parada e completa.

- O título, o texto e os botões da abertura sobem 1,5rem e aparecem em 0,9s, um depois do outro.
- As três primeiras pegadas do leito "pisam" ao abrir a página: surgem maiores e borradas e assentam. As outras pisam conforme a rolagem, e as da trilha do Vale, ao entrar na tela.
- Ao rolar, o sol, a serra, a caatinga e as camadas descem 9, 6, 3,5 e 1,5rem, e o leito fica parado.
- O painel do botão "Menu" desce em 0,35s.

## Diferenças em relação ao site em Astro

- A página inicial não mostra "Últimas ações": o portal não tem página que misture as áreas (`acoes`). No lugar, há um cartão por área.
- O rodapé não diz que o site nunca mostra a localização dos sítios, porque as coordenadas são públicas, salvo as que foram ocultadas (veja `turismo`).
- O rodapé mostra as seis logos do catálogo de artesãos, por pedido de 2026-12-23, no lugar dos nomes com "logo provisório". A do instituto federal é a do Sertão Paraibano, Campus Sousa, e não a do catálogo de referência.
- As contas de Instagram dos grupos da UFPB e da UFCG vieram do site em Astro. O formulário de contato não veio.
- Ficam de fora as partes que ainda não existem no portal: subprojetos, agenda, "o que vem por aí" e contato.
