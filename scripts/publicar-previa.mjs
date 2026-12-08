/**
 * npm run publicar-previa
 *
 * Publica a PRÉVIA do site no Netlify, para mostrar a pessoas de outros lugares.
 * 1. Monta o site com o endereço da prévia (para as prévias do WhatsApp funcionarem).
 * 2. Envia a pasta dist/ para o Netlify.
 *
 * Na primeira vez é preciso entrar na conta: npx netlify-cli login
 * O endereço da prévia fica guardado em .netlify/previa.json.
 */
import { execSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

const NETLIFY = 'npx -y netlify-cli@27.23.1';

let config;
try {
  config = JSON.parse(readFileSync('.netlify/previa.json', 'utf8'));
} catch {
  console.error('Prévia ainda não configurada: falta o arquivo .netlify/previa.json (siteId e url).');
  process.exit(1);
}

const rodar = (cmd, env = {}) => execSync(cmd, { stdio: 'inherit', env: { ...process.env, ...env } });

console.log(`\nMontando o site para ${config.url} ...\n`);
rodar('npm run build', { SITE_URL: config.url });

console.log('\nEnviando para o Netlify...\n');
rodar(`${NETLIFY} deploy --prod --no-build --dir dist --site ${config.siteId} --message "Prévia do protótipo"`);

console.log(`\nPronto! Prévia no ar: ${config.url}\n`);
