# Design

## Context

O visual veio do site em Astro. O cabeçalho, o rodapé, o menu e a página inicial estão em `visual-site`. Aqui está o que vale para todas as telas. O conteúdo de cada tela está no design da área dela, em "Layout das telas".

Os valores moram em três arquivos: `src/styles/tema.css` (tema), `frontend/src/portal.css` (daisyUI e painel) e `frontend/src/site.css` (páginas públicas).

## Cores

| Nome | Valor | Uso |
| --- | --- | --- |
| folhelho | `#2a1e17` | texto, contornos e faixas escuras |
| folhelho claro | `#3f2e24` | superfície sobre faixa escura |
| osso | `#f1ebdf` | fundo das páginas |
| osso claro | `#faf6ee` | cartões e campos |
| arenito | `#e3c9a0` | faixa de título e faixas claras |
| arenito escuro | `#c9a777` | bordas sobre arenito |
| ocre | `#d49a2a` | botão principal, sempre com texto escuro |
| ocre claro | `#f0b84a` | destaque e foco sobre fundo escuro |
| óxido | `#9a3b1f` | links, erros e foco |
| caatinga | `#56613a` | sucesso e ícones |
| caatinga claro | `#a7b47c` | ilustrações |
| céu | `#f4ddb0` | ilustrações |
| texto suave | `#5b4a3e` | texto secundário e borda dos campos |
| borda | `#d8ccb6` | linhas finas |

Sobre arenito, o texto suave escurece para `#4a382c`. Sobre folhelho, clareia para `#d9cdb9`, os links passam a ocre claro e as bordas a `#5a463a`.

**Tema do daisyUI ("portal", só claro):** base osso, osso claro e borda; `primary` ocre; `secondary` óxido; `accent` e `success` caatinga; `neutral` folhelho; `info` caatinga claro; `warning` arenito; `error` óxido. Cantos de 0,5 rem nos campos e 0,75 rem nas caixas, borda de 1 px, sem relevo.

**Categorias do catálogo:** terracota `#a5533a`, ocre `#d9a441`, verde `#55604a`, azul `#2f6f82` e roxo `#7a3f63`. O nome da categoria sempre aparece junto da cor.

## Letras

- **Títulos:** Big Shoulders Display, variável. Reserva: Arial Narrow, Roboto Condensed.
- **Texto:** Atkinson Hyperlegible Next, variável, feita para quem enxerga mal. Reserva: Segoe UI e a do sistema.
- As duas vêm do pacote Fontsource, com licença aberta, e são servidas pelo portal.

| Nome | Tamanho em rem |
| --- | --- |
| pequeno, base, grande, extra | 0,9375, 1,0625, 1,25 e 1,5 |
| título 3 | 1,6 a 2,1 (`1.3rem + 1vw`) |
| título 2 | 2,4 a 4,25 (`1.6rem + 3.4vw`) |
| título 1 | 3,1 a 7,5 (`1.8rem + 6.2vw`) |
| faixa de título | 2,8 a 6 (`1.8rem + 4.5vw`); nomes com mais de 40 letras, 2,3 a 4,25 (`1.5rem + 3vw`) |

Títulos em peso 800, com altura de linha 0,95 (1,05 no título 3) e linhas equilibradas. Texto com altura de linha 1,6.

## Medidas e formas

- Conteúdo público com até 76 rem de largura. Texto corrido com até 42 rem.
- Espaço entre seções de 3,5 a 7,5 rem (`2rem + 6vw`). Margem lateral de 1 a 2,5 rem (`0.4rem + 2.6vw`).
- **Seixo:** cantos desiguais, como pedra de rio: `1.4 0.6 1.6 0.8 rem`. Cartões pares usam o segundo formato, `0.7 1.5 0.8 1.7 rem`.
- Botões públicos em pílula. Movimentos com a curva `cubic-bezier(0.2, 0.9, 0.25, 1.15)`, que passa um pouco do ponto, como um passo; imagens, com `cubic-bezier(0.25, 0.8, 0.3, 1)`.

## Peças das páginas públicas

| Peça | Como é |
| --- | --- |
| Faixa de título | fundo arenito, caminho desde o início em 0,875 rem, título, frase de abertura e uma trilha de pegadas clara no canto direito |
| Divisor | borda irregular entre duas faixas, com um veio de outra cor; três formas |
| Cartão | fundo osso claro, borda de 2 px folhelho, seixo e sombra dura de 4 por 5 px, sem desfoque; ao passar o mouse, sobe, inclina 0,4 grau e a sombra vai a 8 por 10 px; título em 1,6 rem; o link do título cobre o cartão inteiro |
| Imagem do cartão | 4 por 3, cortada para encher; 2 por 1 nos cartões largos |
| Grade | quantos cartões couberem, com no mínimo 17 rem cada e 1,5 rem entre eles |
| Selo | etiqueta de 0,8125 rem com borda fina e cantos desiguais; a versão escura tem texto ocre claro |
| Botão | borda de 2 px folhelho, sombra dura de 3 px embaixo, altura mínima de 3 rem (2,75 no pequeno); ao apertar, desce 3 px e perde a sombra; o principal é ocre |
| Ícone redondo | 2,6 rem, fundo arenito, borda de 2 px |
| Número | quadro folhelho com o valor em ocre claro e tamanho de título 3 |
| Caminho numerado | bolas ocre com o número, ligadas por uma linha tracejada |
| Foto | 4 por 3, inteira, sem corte, com borda de 2 px e seixo |
| Data e local | texto pequeno com ícone |
| Páginas de lista | "Anterior", "Página X de Y" e "Próxima", só quando há mais de uma |

Os ícones são traços de 1,8 em um quadro de 24, desenhados em `templates/_icone.html`: tour, cubo, pote, mapa, rota, seta, calendário, local, arroba, info, escola e caatinga.

**Movimento:** só para quem não pediu menos movimento no aparelho.

## Painel

- Mais sóbrio que o site, para o trabalho do dia a dia: componentes do daisyUI com o mesmo tema, sem ilustração.
- **Barra** folhelho, com "Painel do portal", o botão "Sair" e, na linha de baixo, só o que a pessoa pode: Início, Pessoas, Aprovações, Registros, Categorias, Equipe e realizadores, Modelos 3D, Locais, Roteiros, Dinotour, Ações, Infográfico, "Meu perfil de artesão" ou "de guia", Meus portfólios e Trocar senha.
- **Conteúdo** em uma coluna de até 56 rem, com 1,5 rem entre as partes. Título da tela em tamanho de título 3.
- **Mensagem** do resultado da última ação no alto do conteúdo.
- **Lista:** um quadro osso claro por item, com o nome, uma linha de detalhes e os botões. Funciona igual no celular, sem tabela.
- **Formulário:** até 32 rem de largura, nome do campo em negrito em cima, ajuda e erro embaixo, botão principal e "Cancelar".
- **Etiquetas:** verde para o que está no site, arenito para o que falta conferir, contorno para o que está fora do site e óxido para conta desativada.
- **Exclusão:** "Excluir" abre, no mesmo lugar e sem JavaScript, a consequência e "Confirmar exclusão", em óxido.
- **Foco:** contorno de 3 px óxido, ou ocre claro sobre fundo escuro.

As telas de entrar e de acesso negado são uma coluna no centro, sem barra nem cabeçalho.

## Artes

Um texto não reproduz estas imagens: quem refizer o portal precisa **copiar os arquivos**.

| Arquivo | O que é |
| --- | --- |
| `paginas/static/paginas/pegada.webp` | a pegada, marca do projeto |
| `paginas/static/paginas/favicon.png`, `apple-touch-icon.png` | ícones, 64 e 180 px, feitos da pegada |
| `paginas/static/paginas/ilustra-*.svg` | ilustrações dos cartões: pegadas, estratos, caatinga e escola |
| `templates/desenhos/abertura.html` | paisagem da página inicial, em quatro camadas: serra, caatinga, estratos e leito com pegadas |
| `templates/desenhos/trilha_titulo.html`, `trilha_vale.html` | trilhas de pegadas |
| `catalogo/static/catalogo/` | capa, faixa, morros, seixos, pegadas por cor, ícones e logos do catálogo |
| `catalogo/fontes/` | JetBrains Mono, usada no catálogo, com a licença |
| `acoes/modelo/` | modelo que acha rostos, com a licença; não é arte, mas também precisa ser copiado |

As ilustrações, a paisagem e as trilhas são geradas por `frontend/gerar-desenhos.mjs`, a partir de `src/lib/desenhos.ts`. A pegada sai de um original que **não está no repositório** (`fotos-originais/pegadas.png`, usado por `scripts/gerar-pegada.mjs`).

## Conferência

Os testes conferem a estrutura das páginas, os valores das cores, as fontes e o contraste. As medidas e o resultado na tela não têm teste: confira no navegador, no celular e no computador.
