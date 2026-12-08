/**
 * Desenhos originais em SVG (pegadas, estratos, caatinga).
 * Cada função devolve um trecho de SVG em texto, para usar com set:html.
 */

/** Pegada de três dedos (terópode), desenhada numa caixa de 64x64 com centro em (32,34). */
export const PEGADA_D =
  'M27.4 40C27 28 29.4 14 32 3.5c2.6 10.5 5 24.5 4.6 36.5z M24 44.5C19 35.5 13 24.5 8.2 13.5c8 6.8 16.6 15.2 22.8 24.5z M40 44.5C45 35.5 51 24.5 55.8 13.5c-8 6.8-16.6 15.2-22.8 24.5z M32 58c-5.6 0-8.9-4.6-8.7-10.3C23.5 41.6 27.1 37.5 32 37.5s8.5 4.1 8.7 10.2c.2 5.7-3.1 10.3-8.7 10.3z';

/** Pegada arredondada (saurópode). */
export const PEGADA_REDONDA =
  '<path d="M32 61c-11.8 0-19.5-8.6-19.5-20.2C12.5 29.6 20.4 21 32.4 21 44 21 51.5 29.3 51.5 40.3 51.5 52.4 43.6 61 32 61z"/><ellipse cx="19.5" cy="15" rx="4.2" ry="6" transform="rotate(-24 19.5 15)"/><ellipse cx="30.5" cy="10.5" rx="4.2" ry="6.2" transform="rotate(-6 30.5 10.5)"/><ellipse cx="42" cy="12.5" rx="4" ry="5.8" transform="rotate(14 42 12.5)"/>';

interface OpPegada {
  x: number;
  y: number;
  escala?: number;
  giro?: number;
  cor?: string;
  opacidade?: number;
  redonda?: boolean;
  classe?: string;
  estilo?: string;
}

/** Uma pegada posicionada pelo centro. Com classe "pegada-pisa" ela "pisa" ao rolar. */
export function pegada({ x, y, escala = 1, giro = 0, cor = 'currentColor', opacidade = 1, redonda = false, classe = '', estilo = '' }: OpPegada) {
  const forma = redonda ? PEGADA_REDONDA : `<path d="${PEGADA_D}"/>`;
  return `<g transform="translate(${x} ${y}) rotate(${giro}) scale(${escala}) translate(-32 -34)"><g class="${classe}" style="transform-box:fill-box;transform-origin:center;${estilo}" fill="${cor}" opacity="${opacidade}">${forma}</g></g>`;
}

/** Trilha de passos alternados (esquerdo/direito) ao longo de uma reta. */
export function trilha(op: {
  de: [number, number];
  para: [number, number];
  passos: number;
  escala?: number | ((i: number) => number);
  cor?: string;
  opacidade?: number;
  afastamento?: number;
  classe?: string | ((i: number) => string);
  redonda?: boolean;
}) {
  const { de, para, passos, cor, opacidade, afastamento = 14, redonda } = op;
  const dx = para[0] - de[0];
  const dy = para[1] - de[1];
  const ang = (Math.atan2(dy, dx) * 180) / Math.PI + 90; // pegada aponta na direção do passo
  const len = Math.hypot(dx, dy);
  const nx = -dy / len;
  const ny = dx / len;
  let s = '';
  for (let i = 0; i < passos; i++) {
    const t = passos === 1 ? 0 : i / (passos - 1);
    const lado = i % 2 ? 1 : -1;
    const esc = typeof op.escala === 'function' ? op.escala(i) : (op.escala ?? 1);
    s += pegada({
      x: de[0] + dx * t + nx * afastamento * lado * esc,
      y: de[1] + dy * t + ny * afastamento * lado * esc,
      escala: esc,
      giro: ang + lado * 8,
      cor,
      opacidade,
      redonda,
      classe: typeof op.classe === 'function' ? op.classe(i) : (op.classe ?? ''),
      estilo: `--i:${i}`,
    });
  }
  return s;
}

/** Gerador pseudoaleatório estável (mesmo resultado a cada build). */
export function sorteio(semente: number) {
  let a = semente >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Linha ondulada de uma camada de rocha (de x=0 a x=largura). */
export function ondaCamada(largura: number, y: number, amplitude: number, semente: number, segmentos = 8, fundo?: number) {
  const r = sorteio(semente);
  const passo = largura / segmentos;
  let d = `M0 ${y + (r() - 0.5) * amplitude}`;
  for (let i = 1; i <= segmentos; i++) {
    const x = i * passo;
    const cy = y + (r() - 0.5) * amplitude * 2;
    const ey = y + (r() - 0.5) * amplitude;
    d += ` Q${x - passo / 2} ${cy} ${x} ${ey}`;
  }
  if (fundo !== undefined) d += ` V${fundo} H0Z`;
  return d;
}

/** Árvore da caatinga: tronco com galhos finos e retorcidos, sem folhas. */
export function arvoreCaatinga(x: number, base: number, altura: number, cor: string, semente: number) {
  const r = sorteio(semente);
  const larg = altura * 0.04 + 1.5;
  let s = `<path d="M${x} ${base} q${(r() - 0.5) * 6} ${-altura * 0.5} ${(r() - 0.5) * 8} ${-altura * 0.62}" stroke="${cor}" stroke-width="${larg}" fill="none" stroke-linecap="round"/>`;
  const topoX = x + (r() - 0.5) * 8;
  const topoY = base - altura * 0.62;
  const galhos = 4 + Math.floor(r() * 3);
  for (let i = 0; i < galhos; i++) {
    const ang = -Math.PI / 2 + (i / (galhos - 1) - 0.5) * 2.2 + (r() - 0.5) * 0.3;
    const comp = altura * (0.3 + r() * 0.25);
    const mx = topoX + Math.cos(ang) * comp * 0.5 + (r() - 0.5) * 6;
    const my = topoY + Math.sin(ang) * comp * 0.5;
    const fx = topoX + Math.cos(ang) * comp;
    const fy = topoY + Math.sin(ang) * comp;
    s += `<path d="M${topoX} ${topoY} Q${mx} ${my} ${fx} ${fy}" stroke="${cor}" stroke-width="${larg * 0.55}" fill="none" stroke-linecap="round"/>`;
    // copa rala
    s += `<ellipse cx="${fx}" cy="${fy}" rx="${comp * 0.32}" ry="${comp * 0.2}" fill="${cor}" opacity="0.55"/>`;
  }
  return s;
}

/** Cacto colunar genérico, com braços. */
export function cacto(x: number, base: number, altura: number, cor: string, semente: number) {
  const r = sorteio(semente);
  const l = Math.max(4, altura * 0.11);
  let s = `<rect x="${x - l / 2}" y="${base - altura}" width="${l}" height="${altura}" rx="${l / 2}" fill="${cor}"/>`;
  const bracos = 1 + Math.floor(r() * 2);
  for (let i = 0; i < bracos; i++) {
    const lado = i % 2 ? 1 : -1;
    const by = base - altura * (0.35 + r() * 0.25);
    const ba = altura * (0.25 + r() * 0.2);
    const bx = x + lado * (l * 1.5);
    s += `<path d="M${x} ${by} H${bx} V${by - ba}" stroke="${cor}" stroke-width="${l * 0.8}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>`;
  }
  return s;
}
