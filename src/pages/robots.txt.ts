import type { APIRoute } from 'astro';
import { INDEXAR } from '../config';

/** robots.txt: bloqueia buscadores enquanto INDEXAR = false (src/config.ts). */
export const GET: APIRoute = () =>
  new Response(INDEXAR ? 'User-agent: *\nAllow: /\nDisallow: /guia-de-estilo\n' : 'User-agent: *\nDisallow: /\n', {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
