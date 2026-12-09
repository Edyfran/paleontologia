/**
 * Gera a imagem da pegada usada em todo o site a partir de fotos-originais/pegadas.png.
 *   npm run pegada
 *   npm run pegada -- caminho/outra-pegada.png
 *
 * Saídas (sem nenhum metadado):
 *   public/icones/pegada.webp  ícones, trilhas, marcadores de lista
 *   public/favicon.png         ícone da aba do navegador
 *   public/apple-touch-icon.png ícone ao salvar o site na tela do celular
 *
 * Depois de trocar a imagem, rode também `npm run og` para atualizar a imagem de prévia.
 */
import sharp from 'sharp';
import { existsSync, mkdirSync } from 'node:fs';

const origem = process.argv[2] || 'fotos-originais/pegadas.png';
if (!existsSync(origem)) {
  console.error(`Não encontrei ${origem}. Coloque a imagem da pegada (PNG com fundo transparente) nesse caminho.`);
  process.exit(1);
}

mkdirSync('public/icones', { recursive: true });

// Corta a borda transparente e deixa a imagem quadrada, com a pegada centralizada.
const recortada = await sharp(origem).trim().toBuffer({ resolveWithObject: true });
const lado = Math.max(recortada.info.width, recortada.info.height);
const quadrada = await sharp(recortada.data)
  .resize(lado, lado, { fit: 'contain', background: { r: 0, g: 0, b: 0, alpha: 0 } })
  .png()
  .toBuffer();

await sharp(quadrada).resize(256, 256).webp({ quality: 90, alphaQuality: 100 }).toFile('public/icones/pegada.webp');
await sharp(quadrada).resize(64, 64).png({ palette: true }).toFile('public/favicon.png');

// No celular o ícone fica sobre um fundo claro com margem.
const miolo = await sharp(quadrada).resize(132, 132).png().toBuffer();
await sharp({ create: { width: 180, height: 180, channels: 4, background: '#f1ebdf' } })
  .composite([{ input: miolo, gravity: 'centre' }])
  .png()
  .toFile('public/apple-touch-icon.png');

console.log('Pronto: public/icones/pegada.webp, public/favicon.png e public/apple-touch-icon.png');
