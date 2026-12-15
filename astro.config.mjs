// @ts-check
import { defineConfig } from 'astro/config';
import tailwindcss from '@tailwindcss/vite';
import { satteri } from '@astrojs/markdown-satteri';
import { placeholderMarkdown } from './src/lib/markdown-placeholder.mjs';

export default defineConfig({
  // Endereço provisório: troque pelo subdomínio definitivo quando a SECTIES confirmar.
  // Ele é usado para montar os links de prévia (Open Graph) no WhatsApp e no Instagram.
  // A variável SITE_URL troca o endereço numa publicação de prévia (ex.: Netlify).
  site: process.env.SITE_URL || 'https://paleo.secties.pb.gov.br',

  // Estrutura de idiomas pronta (RNF08). Por enquanto só o português tem conteúdo.
  i18n: {
    locales: ['pt', 'en', 'es'],
    defaultLocale: 'pt',
    routing: { prefixDefaultLocale: false },
  },

  // Endereços antigos (antes "frentes", agora "subprojetos"), para links já compartilhados.
  redirects: {
    '/frentes': '/subprojetos',
    '/frentes/[...id]': '/subprojetos/[...id]',
  },

  devToolbar: { enabled: false },

  prefetch: { prefetchAll: false, defaultStrategy: 'hover' },

  markdown: {
    processor: satteri({ hastPlugins: [placeholderMarkdown] }),
  },

  vite: {
    plugins: [tailwindcss()],
    // O visualizador 3D (model-viewer, ~1 MB) fica num arquivo à parte, baixado só
    // quando alguém clica em "Ver em 3D" (RNF04). Por isso o limite do aviso é maior.
    build: { chunkSizeWarningLimit: 1100 },
  },
});
