/**
 * Roda sozinho antes de cada "npm run build".
 * Impede a publicação se alguma imagem em public/ tiver metadados
 * (GPS, data, aparelho), que poderiam revelar a localização de um sítio (RNF06).
 * Também avisa sobre fotos acima de ~300 KB (RNF07).
 */
import sharp from 'sharp';
import { readdir, stat } from 'node:fs/promises';
import path from 'node:path';

const PASTA = process.argv[2] ?? 'public';
const EXT = new Set(['.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.avif', '.gif']);
const LIMITE = 300 * 1024;

async function* listar(pasta) {
  for (const item of await readdir(pasta, { withFileTypes: true })) {
    const c = path.join(pasta, item.name);
    if (item.isDirectory()) yield* listar(c);
    else if (EXT.has(path.extname(item.name).toLowerCase())) yield c;
  }
}

const comMetadados = [];
const grandes = [];
let total = 0;
for await (const arq of listar(PASTA)) {
  total++;
  const m = await sharp(arq).metadata();
  if (m.exif || m.xmp || m.iptc || m.tifftagPhotoshop) comMetadados.push(arq);
  const { size } = await stat(arq);
  if (size > LIMITE * 1.15 && !arq.includes(`${path.sep}og${path.sep}`)) grandes.push(`${arq} (${(size / 1024).toFixed(0)} KB)`);
}

if (grandes.length) {
  console.warn(`\nAviso: ${grandes.length} imagem(ns) acima de ~300 KB. Rode "npm run fotos" com a original:\n  ${grandes.join('\n  ')}\n`);
}
if (comMetadados.length) {
  console.error(
    `\nPUBLICAÇÃO BLOQUEADA: ${comMetadados.length} imagem(ns) com metadados (podem conter GPS):\n  ${comMetadados.join('\n  ')}\n\n` +
      'Coloque a foto original em fotos-originais/ e rode "npm run fotos". Depois apague a versão acima.\n',
  );
  process.exit(1);
}
console.log(`Fotos conferidas: ${total} imagem(ns) em ${PASTA}/, nenhuma com metadados.`);
