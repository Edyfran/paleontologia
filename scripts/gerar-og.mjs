/**
 * npm run og
 * Gera public/og/padrao.png (1200x630): a imagem que aparece quando alguém
 * compartilha uma página do site no WhatsApp ou no Instagram.
 * Rode de novo se mudar as cores do tema ou a imagem da pegada.
 */
import sharp from 'sharp';
import { mkdir } from 'node:fs/promises';
import { trilha, ondaCamada } from '../src/lib/desenhos.ts';

const W = 1200, H = 630;
const camadas = ['#e6c48d', '#b9643a', '#dcb886', '#9a3b1f', '#e3c9a0', '#c9a777']
  .map((c, i) => `<path d="${ondaCamada(W, 380 + i * 30, 8, 11 + i, 8, H)}" fill="${c}"/>`).join('');
// O sharp não busca /icones/... como o navegador: a pegada vai embutida no SVG.
const pegadaPng = await sharp('public/icones/pegada.webp').png().toBuffer();
const imagem = `data:image/png;base64,${pegadaPng.toString('base64')}`;
const pegadas = trilha({ de: [700, 640], para: [1150, 420], passos: 5, escala: (i) => 1.9 - i * 0.2, opacidade: 0.9, afastamento: 22, imagem });

const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">
  <defs><linearGradient id="c" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f6e5c3"/><stop offset="1" stop-color="#eec27f"/></linearGradient></defs>
  <rect width="${W}" height="${H}" fill="url(#c)"/>
  <circle cx="1020" cy="140" r="80" fill="#fbefd4"/>
  <path d="M0 330 L120 310 L300 308 L360 285 L560 282 L620 305 L820 310 L880 286 L1080 282 L1200 300 V630 H0Z" fill="#d4b383"/>
  <path d="${ondaCamada(W, 352, 12, 3, 6, H)}" fill="#a7b47c"/>
  ${camadas}
  <path d="${ondaCamada(W, 520, 6, 5, 8, H)}" fill="#dcb886"/>
  ${pegadas}
  <text x="64" y="150" font-family="Arial Narrow, Arial, Helvetica, sans-serif" font-weight="700" font-size="76" fill="#2a1e17" letter-spacing="-1">Pegadas na pedra,</text>
  <text x="64" y="232" font-family="Arial Narrow, Arial, Helvetica, sans-serif" font-weight="700" font-size="76" fill="#2a1e17" letter-spacing="-1">história no sertão</text>
  <rect x="64" y="262" width="560" height="44" rx="10" fill="#2a1e17"/>
  <text x="84" y="292" font-family="Arial, Helvetica, sans-serif" font-weight="700" font-size="22" fill="#f0b84a">Patrimônio da Bacia do Rio do Peixe, Paraíba</text>
</svg>`;

await mkdir('public/og', { recursive: true });
await sharp(Buffer.from(svg)).png({ compressionLevel: 9, palette: true, quality: 90 }).toFile('public/og/padrao.png');
console.log('Gerado: public/og/padrao.png (1200x630)');
