// Grava os desenhos do site em Astro no formato que o portal usa. Roda à mão,
// na pasta frontend/, quando um desenho muda: node gerar-desenhos.mjs
// Os SVG de templates/desenhos/ entram na página; os outros são arquivos.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { arvoreCaatinga, cacto, ondaCamada, pegada, sorteio, trilha } from '../src/lib/desenhos.ts';

const NA_PAGINA = '../templates/desenhos/';
const ARQUIVOS = '../paginas/static/paginas/';
mkdirSync(NA_PAGINA, { recursive: true });
mkdirSync(ARQUIVOS, { recursive: true });

// Uma casa decimal basta e reduz o arquivo. As escalas ficam com duas.
const enxugar = (svg) =>
  svg
    .replace(/scale\([^)]*\)|opacity="[^"]*"/g, (t) => t.replace(/\d+\.\d{3,}/g, (n) => String(+(+n).toFixed(2))))
    .replace(/-?\d+\.\d{3,}/g, (n) => String(+(+n).toFixed(1)));

// A imagem da pegada aparece uma vez, e cada passo a repete com <use>.
const IMAGEM = /<image href="[^"]*" width="(\d+)" height="(\d+)"\/>/g;
function comPegada(svg, id, endereco) {
  const lado = svg.match(/<image href="[^"]*" width="(\d+)"/)?.[1];
  if (!lado) return svg;
  const definicao = `<defs><image id="${id}" href="${endereco}" width="${lado}" height="${lado}"/></defs>`;
  return definicao + svg.replace(IMAGEM, `<use href="#${id}"/>`);
}

const AVISO = '{# Gerado por frontend/gerar-desenhos.mjs. Não edite à mão. #}\n{% load static %}';
const ESTATICO = "{% static 'paginas/pegada.webp' %}";
const gravarNaPagina = (nome, svg) => writeFileSync(`${NA_PAGINA}${nome}.html`, `${AVISO}${enxugar(svg)}\n`);
const caminho = (d, cor) => `<path d="${d}" fill="${cor}"/>`;

// Abertura da página inicial (src/components/Hero.astro).
const W = 1440;
const H = 560;
const r = sorteio(42);
const serraLonge = 'M0 150 L90 128 L210 126 L260 104 L420 100 L470 122 L640 126 L700 96 L900 92 L950 118 L1110 120 L1170 98 L1330 96 L1440 116 V560 H0Z';
const serraPerto = 'M0 182 L140 160 L300 158 L350 140 L520 138 L580 166 L760 170 L820 146 L1000 142 L1060 168 L1240 172 L1300 150 L1440 152 V560 H0Z';
let vegetacao = '';
for (let i = 0; i < 22; i++) {
  const x = i * 68 + r() * 40;
  const base = 238 + r() * 14;
  vegetacao +=
    i % 5 === 2
      ? cacto(x, base, 50 + r() * 40, '#3f4a2a', i)
      : arvoreCaatinga(x, base, 46 + r() * 46, i % 3 ? '#56613a' : '#4a5432', i + 7);
}
const estratos = ['#e6c48d', '#b9643a', '#dcb886', '#9a3b1f', '#e3c9a0', '#c9a777']
  .map((cor, i) => caminho(ondaCamada(W, 262 + i * 26, 7, 11 + i, 9, H), cor))
  .join('');
const linhasLeito = Array.from(
  { length: 6 },
  (_, i) => `<path d="${ondaCamada(W, 410 + i * 26, 5, 70 + i, 7)}" stroke="#b8925e" stroke-width="1.4" fill="none" opacity=".6"/>`,
).join('');
const passos = trilha({
  de: [540, 515],
  para: [1010, 384],
  passos: 9,
  escala: (i) => 2.1 - i * 0.15,
  opacidade: 0.85,
  afastamento: 22,
  classe: (i) => (i < 3 ? 'passo passo-inicial' : 'passo passo-rolagem'),
});
const camada = (nome, conteudo) =>
  `<svg class="camada camada-${nome}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMax slice" aria-hidden="true" focusable="false">${conteudo}</svg>\n`;
gravarNaPagina(
  'abertura',
  camada('serra', caminho(serraLonge, '#e2c493') + caminho(serraPerto, '#d4b383')) +
    camada('caatinga', caminho(ondaCamada(W, 214, 14, 3, 7, H), '#a7b47c') + vegetacao) +
    camada('estratos', estratos) +
    camada('leito', comPegada(caminho(ondaCamada(W, 392, 6, 5, 8, H), '#dcb886') + linhasLeito + passos, 'pegada-leito', ESTATICO)),
);

// Trilhas da faixa "Visite o Vale" e da faixa de título (CabecalhoPagina.astro).
gravarNaPagina(
  'trilha_vale',
  `<svg class="trilha-vale" viewBox="0 0 600 420" aria-hidden="true" focusable="false">${comPegada(
    trilha({ de: [40, 380], para: [560, 30], passos: 8, escala: 1.25, opacidade: 0.9, afastamento: 22, classe: 'pegada-pisa' }),
    'pegada-vale',
    ESTATICO,
  )}</svg>`,
);
gravarNaPagina(
  'trilha_titulo',
  `<svg class="cab-deco" viewBox="0 0 400 250" aria-hidden="true" focusable="false">${comPegada(
    trilha({ de: [20, 230], para: [380, 20], passos: 6, escala: 0.9, opacidade: 0.22, afastamento: 16 }),
    'pegada-titulo',
    ESTATICO,
  )}</svg>`,
);

// Páginas de idioma sem tradução (IdiomaEmBreve.astro).
gravarNaPagina(
  'trilha_idioma',
  `<svg class="w-64" viewBox="0 0 400 240" aria-hidden="true" focusable="false">${comPegada(
    trilha({ de: [30, 200], para: [370, 40], passos: 5, escala: 1, opacidade: 0.35, afastamento: 18 }),
    'pegada-idioma',
    ESTATICO,
  )}</svg>`,
);

// Ilustrações dos cartões sem foto (ImagemPlaceholder.astro). Vão em <img>, que
// não busca outros arquivos: a pegada segue dentro de cada uma.
const embutida = `data:image/webp;base64,${readFileSync('../public/icones/pegada.webp').toString('base64')}`;
const LARGURA = 400;
const ALTURA = 300;
function gravarIlustracao(nome, fundo, desenho) {
  const cores = Array.isArray(fundo) ? fundo : [fundo, fundo];
  const ceu =
    `<linearGradient id="f" x2="0" y2="1"><stop stop-color="${cores[0]}"/><stop offset="1" stop-color="${cores[1]}"/></linearGradient>` +
    `<path fill="url(#f)" d="M0 0h${LARGURA}v${ALTURA}H0z"/>`;
  const svg = enxugar(ceu + desenho(sorteio(97 + nome.length)));
  // Só agora entra a imagem, para o enxugar não mexer no conteúdo dela.
  writeFileSync(
    `${ARQUIVOS}ilustra-${nome}.svg`,
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${LARGURA} ${ALTURA}">${comPegada(svg, 'p', embutida)}</svg>\n`,
  );
}

gravarIlustracao('pegadas', ['#ead2a8', '#d6b07a'], (s) => {
  let d = '';
  for (let i = 0; i < 7; i++)
    d += `<path d="${ondaCamada(LARGURA, 30 + i * 42 + s() * 10, 6, 1 + i, 5)}" stroke="#b98e5a" stroke-width="1.2" fill="none" opacity=".55"/>`;
  d += trilha({ de: [40 + s() * 30, 270], para: [330 + s() * 30, 40], passos: 6, escala: 0.75, opacidade: 0.75, afastamento: 18 });
  return d + pegada({ x: 330, y: 230, escala: 1.1, giro: -30, opacidade: 0.35 });
});
gravarIlustracao(
  'estratos',
  '#e3c9a0',
  () =>
    ['#f0dcb6', '#d9b98a', '#b9643a', '#e6c48d', '#c9a777', '#9a3b1f', '#d8b47c', '#8f6a45']
      .map((cor, i) => caminho(ondaCamada(LARGURA, 10 + i * 38, 8, 3 + i, 6, ALTURA), cor))
      .join('') + pegada({ x: 290, y: 150, escala: 1.4, giro: 18, opacidade: 0.22 }),
);
gravarIlustracao('caatinga', ['#f4ddb0', '#f0c987'], (s) => {
  let d = `<circle cx="${300 + s() * 50}" cy="70" r="34" fill="#f8e7c4" opacity=".9"/>`;
  d += '<path d="M0 190 L60 170 L120 172 L150 150 L230 148 L260 165 L330 160 L400 175 V300 H0Z" fill="#c9a777" opacity=".7"/>';
  d += caminho(ondaCamada(LARGURA, 215, 10, 1, 5, ALTURA), '#a7b47c');
  for (let i = 0; i < 6; i++) d += arvoreCaatinga(20 + i * 70 + s() * 30, 230 + s() * 8, 60 + s() * 40, '#56613a', 10 + i);
  d += cacto(150 + s() * 120, 245, 80, '#3f4a2a', 1);
  return d + caminho(ondaCamada(LARGURA, 255, 6, 6, 4, ALTURA), '#d6b07a');
});
gravarIlustracao('escola', '#56613a', () => {
  let d = '<rect x="18" y="18" width="364" height="210" rx="10" fill="#4a5432" stroke="#c9a777" stroke-width="8"/>';
  d += trilha({ de: [60, 190], para: [330, 60], passos: 5, escala: 0.7, opacidade: 0.85, afastamento: 16 });
  d += '<path d="M60 70 q30 -30 60 0 t60 0" stroke="#f0b84a" stroke-width="3" fill="none" stroke-linecap="round"/>';
  d += '<path d="M0 240h400v60H0z" fill="#3f2e24"/>';
  return d + '<rect x="290" y="232" width="50" height="10" rx="3" fill="#f1ebdf"/><rect x="250" y="234" width="30" height="8" rx="3" fill="#f0b84a"/>';
});
