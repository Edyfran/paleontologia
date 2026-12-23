// Copia para dist/ o que o Tailwind não gera: o HTMX e os arquivos de fonte.
import { cpSync, mkdirSync } from 'node:fs';

mkdirSync('dist/js', { recursive: true });
cpSync('node_modules/htmx.org/dist/htmx.min.js', 'dist/js/htmx.min.js');

// O CSS aponta para ./files/, então as fontes ficam ao lado dele.
for (const fonte of ['atkinson-hyperlegible-next', 'big-shoulders-display', 'jetbrains-mono']) {
  cpSync(`node_modules/@fontsource-variable/${fonte}/files`, 'dist/css/files', {
    recursive: true,
  });
}
