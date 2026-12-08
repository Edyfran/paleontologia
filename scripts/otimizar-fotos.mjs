/**
 * npm run fotos
 *
 * Converte as fotos de "fotos-originais/" para o site:
 *  - WebP com no máximo ~300 KB (RNF07), até 1600 px no lado maior;
 *  - SEM nenhum metadado: localização GPS, data, modelo do celular etc. (RNF06);
 *  - uma cópia JPG 1200x630 em public/fotos/og/ para a prévia no WhatsApp.
 *
 * As fotos prontas vão para "public/fotos/", com a mesma estrutura de pastas.
 * Ex.: fotos-originais/oficina-sousa/IMG 0001.JPG -> public/fotos/oficina-sousa/img-0001.webp
 *
 * Uso:  npm run fotos            (só converte fotos novas ou alteradas)
 *       npm run fotos -- --tudo  (converte todas de novo)
 */
import sharp from 'sharp';
import { readdir, stat, mkdir, writeFile, rm } from 'node:fs/promises';
import path from 'node:path';

const args = process.argv.slice(2);
const TUDO = args.includes('--tudo');
const [ORIGEM = 'fotos-originais', DESTINO = 'public/fotos'] = args.filter((a) => !a.startsWith('--'));

const LIMITE = 300 * 1024; // 300 KB
const LADO_MAX = 1600;
const EXTENSOES = new Set(['.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.avif', '.gif']);

/** Nome de arquivo seguro: minúsculas, sem acentos, sem espaços. */
const limparNome = (nome) =>
  nome.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9.-]+/g, '-').replace(/-+/g, '-').replace(/^-|-$/g, '');

async function* listar(pasta) {
  for (const item of await readdir(pasta, { withFileTypes: true })) {
    const caminho = path.join(pasta, item.name);
    if (item.isDirectory()) yield* listar(caminho);
    else if (EXTENSOES.has(path.extname(item.name).toLowerCase())) yield caminho;
  }
}

/** true se o arquivo tem qualquer metadado que possa revelar local, data ou aparelho. */
export async function temMetadados(arquivo) {
  const m = await sharp(arquivo).metadata();
  return Boolean(m.exif || m.xmp || m.iptc || m.tifftagPhotoshop);
}

/** Procura a marca do bloco de GPS (tag 0x8825) dentro do EXIF. */
function exifTemGps(exif) {
  if (!exif) return false;
  for (let i = 0; i < exif.length - 1; i++) {
    if ((exif[i] === 0x88 && exif[i + 1] === 0x25) || (exif[i] === 0x25 && exif[i + 1] === 0x88)) return true;
  }
  return false;
}

/** Gera WebP abaixo do limite, baixando qualidade e, se preciso, o tamanho. */
async function gerarWebp(entrada) {
  for (const lado of [LADO_MAX, 1400, 1200, 1000]) {
    for (let q = 82; q >= 50; q -= 8) {
      // .rotate() aplica a orientação do celular antes de descartar os metadados.
      // O sharp NÃO copia metadados para a saída (não usamos withMetadata/keepMetadata).
      const buf = await sharp(entrada)
        .rotate()
        .resize({ width: lado, height: lado, fit: 'inside', withoutEnlargement: true })
        .webp({ quality: q, effort: 5 })
        .toBuffer();
      if (buf.length <= LIMITE) return { buf, q, lado };
    }
  }
  const buf = await sharp(entrada).rotate().resize({ width: 900, height: 900, fit: 'inside' }).webp({ quality: 45 }).toBuffer();
  return { buf, q: 45, lado: 900 };
}

async function main() {
  try {
    await stat(ORIGEM);
  } catch {
    console.log(`Pasta "${ORIGEM}" não encontrada. Crie a pasta e coloque as fotos nela.`);
    process.exit(1);
  }

  let convertidas = 0, puladas = 0, falhas = 0;
  console.log(`\nConvertendo fotos de "${ORIGEM}" para "${DESTINO}"...\n`);

  for await (const entrada of listar(ORIGEM)) {
    const rel = path.relative(ORIGEM, entrada);
    const pastaRel = path.dirname(rel).split(path.sep).map(limparNome).join('/');
    const base = limparNome(path.basename(rel, path.extname(rel)));
    const saida = path.join(DESTINO, pastaRel, `${base}.webp`);
    const saidaOg = path.join(DESTINO, 'og', pastaRel, `${base}.jpg`);

    try {
      if (!TUDO) {
        const [e, s] = await Promise.all([stat(entrada), stat(saida).catch(() => null)]);
        if (s && s.mtimeMs >= e.mtimeMs) { puladas++; continue; }
      }

      const original = await sharp(entrada).metadata();
      const tinhaGps = exifTemGps(original.exif);
      const tinhaMeta = Boolean(original.exif || original.xmp || original.iptc);

      const { buf, q, lado } = await gerarWebp(entrada);
      await mkdir(path.dirname(saida), { recursive: true });
      await writeFile(saida, buf);

      const og = await sharp(entrada).rotate().resize(1200, 630, { fit: 'cover', position: 'attention' }).jpeg({ quality: 78, mozjpeg: true }).toBuffer();
      await mkdir(path.dirname(saidaOg), { recursive: true });
      await writeFile(saidaOg, og);

      // Conferência obrigatória: se sobrou qualquer metadado, apaga e acusa erro.
      for (const arq of [saida, saidaOg]) {
        if (await temMetadados(arq)) {
          await rm(arq, { force: true });
          throw new Error(`metadados encontrados em ${arq}; arquivo apagado por segurança`);
        }
      }

      const kb = (buf.length / 1024).toFixed(0);
      const aviso = tinhaGps ? ' | tinha GPS: REMOVIDO' : tinhaMeta ? ' | metadados removidos' : '';
      console.log(`  ok  ${rel}  ->  ${path.relative('.', saida).replaceAll('\\', '/')}  (${kb} KB, ${lado}px, q${q}${aviso})`);
      convertidas++;
    } catch (erro) {
      console.error(`  ERRO  ${rel}: ${erro.message}`);
      falhas++;
    }
  }

  console.log(`\nPronto: ${convertidas} convertida(s), ${puladas} já estavam prontas, ${falhas} com erro.`);
  if (convertidas) console.log(`Use no Markdown o caminho começando em /fotos/, ex.: capa: "/fotos/${'nome-da-pasta'}/foto.webp"`);
  if (falhas) process.exit(1);
}

main();
