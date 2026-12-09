/**
 * Modelo de conteúdo do site.
 *
 * Ele espelha o Ghost para facilitar a migração:
 *  - cada AÇÃO é um "post" do Ghost;
 *  - cada SUBPROJETO é uma "página" do Ghost + uma "tag" com o mesmo nome;
 *  - "tipo" e "subprojeto" funcionam como as tags do post.
 * Veja a seção "Migração para Ghost" no README.md.
 */
import { defineCollection, reference } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

/** Tipos de ação do RF04. A chave vira a tag do Ghost (ex.: #tipo-campo). */
export const TIPOS_ACAO = {
  campo: 'Campo',
  laboratorio: 'Laboratório',
  oficina: 'Oficina',
  palestra: 'Palestra',
  escola: 'Escola',
  exposicao: 'Exposição',
  defesa: 'Defesa',
  'material-didatico': 'Material didático',
} as const;

export type TipoAcao = keyof typeof TIPOS_ACAO;

const foto = z.object({
  src: z.string(), // caminho em /public, ex.: /fotos/oficina-escola/01.webp
  alt: z.string(), // descrição da foto para quem usa leitor de tela (obrigatório)
  credito: z.string().optional(),
});

const acoes = defineCollection({
  loader: glob({ pattern: '**/[^_]*.md', base: './src/content/acoes' }),
  schema: z.object({
    titulo: z.string(),
    data: z.coerce.date(),
    resumo: z.string().max(240, 'O resumo deve ter até 240 caracteres.'),
    tipo: z.enum(Object.keys(TIPOS_ACAO) as [TipoAcao, ...TipoAcao[]]),
    subprojeto: reference('subprojetos'),
    municipio: z.string(), // só o município, NUNCA coordenadas (RNF06)
    capa: z.string().optional(),
    capa_alt: z.string().optional(),
    galeria: z.array(foto).default([]),
    destaque: z.boolean().default(false),
    exemplo: z.boolean().default(false), // true = ação fictícia do protótipo
  }),
});

const subprojetos = defineCollection({
  loader: glob({ pattern: '**/[^_]*.md', base: './src/content/subprojetos' }),
  schema: z.object({
    titulo: z.string(),
    titulo_curto: z.string(),
    resumo: z.string(),
    ordem: z.number(),
    icone: z.string(),
    fase: z.enum(['1', '2', '3']),
    fase_texto: z.string().optional(),
    objetivos: z.array(z.string()).default([]),
    periodo: z.string(),
    situacao: z.string(),
    coordenacao: z.string(),
    equipe: z.array(z.string()).default([]),
    grupo_responsavel: z.string(),
    financiador: z.string(),
    processo: z.string(),
    linha_pesquisa: z.string(),
    municipios: z.array(z.string()).default([]),
    importancia: z.string(),
    resultados: z.array(z.string()).default([]),
    videos: z.array(z.object({ titulo: z.string(), url: z.string() })).default([]),
    capa: z.string().optional(),
    capa_alt: z.string().optional(),
    link_externo: z.object({ texto: z.string(), url: z.string() }).optional(),
  }),
});

export const collections = { acoes, subprojetos };
