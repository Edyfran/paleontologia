# Design

## Modelos de página

- `publico.html` traz cabeçalho, aviso de construção e rodapé. Quem o estende direto, como o Dinotour e o catálogo, mantém o próprio miolo.
- `interna.html` estende `publico.html` e acrescenta a faixa de título. Blocos: `migalhas`, `titulo_pagina`, `intro` e `publico`.
- Os botões do daisyUI só ganham o formato do site dentro de `.visual-site`, que `interna.html` e a página inicial aplicam. Assim o painel, o Dinotour e o catálogo não mudam.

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

## Movimento

Só CSS, dentro de `prefers-reduced-motion: no-preference`. Sem suporte do navegador, a cena fica parada e completa.
