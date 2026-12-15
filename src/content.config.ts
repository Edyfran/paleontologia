/**
 * Modelo de conteúdo do site.
 *
 * Ele espelha o Ghost para facilitar a migração:
 *  - cada AÇÃO é um "post" do Ghost;
 *  - cada SUBPROJETO e cada EIXO é uma "página" do Ghost + uma "tag" com o mesmo nome;
 *  - "tipo", "subprojeto" e "eixo" funcionam como as tags do post.
 * Veja a seção "Migração para Ghost" no README.md.
 *
 * Coleções do Complexo Científico do Sertão (cronograma de entregas, RF01 a RF17):
 * eixos, eventos, cursos, modelos3d, artesaos, materiais, videos360 e parcerias.
 */
import { defineCollection, reference } from 'astro:content';
import { glob, file } from 'astro/loaders';
import { z } from 'astro/zod';

/** Tipos de ação. A chave vira a tag do Ghost (ex.: #tipo-campo). */
export const TIPOS_ACAO = {
  campo: 'Campo',
  laboratorio: 'Laboratório',
  oficina: 'Oficina',
  palestra: 'Palestra',
  escola: 'Escola',
  exposicao: 'Exposição',
  defesa: 'Defesa',
  'material-didatico': 'Material didático',
  // Do cronograma do Complexo Científico (RF07)
  'roda-de-conversa': 'Roda de conversa',
  feira: 'Feira',
  'impressao-3d': 'Impressão 3D',
  curso: 'Curso',
  'educacao-ambiental': 'Educação ambiental',
} as const;

export type TipoAcao = keyof typeof TIPOS_ACAO;

/** Situação de um produto do cronograma (RF02). */
export const SITUACOES_PRODUTO = {
  'a-confirmar': 'Situação a confirmar',
  previsto: 'Previsto',
  'em-producao': 'Em produção',
  entregue: 'Entregue',
} as const;

const foto = z.object({
  src: z.string(), // caminho em /public, ex.: /fotos/oficina-escola/01.webp
  alt: z.string(), // descrição da foto para quem usa leitor de tela (obrigatório)
  credito: z.string().optional(),
});

/** Licenças aceitas para modelos 3D, e-books e cadernos (RNF09). */
export const LICENCAS = {
  'cc-by': { nome: 'CC BY 4.0', url: 'https://creativecommons.org/licenses/by/4.0/deed.pt-br' },
  'cc-by-sa': { nome: 'CC BY-SA 4.0', url: 'https://creativecommons.org/licenses/by-sa/4.0/deed.pt-br' },
  'cc-by-nc': { nome: 'CC BY-NC 4.0', url: 'https://creativecommons.org/licenses/by-nc/4.0/deed.pt-br' },
  'cc-by-nc-sa': { nome: 'CC BY-NC-SA 4.0', url: 'https://creativecommons.org/licenses/by-nc-sa/4.0/deed.pt-br' },
  'a-definir': { nome: '[Licença a definir]', url: '' },
} as const;
type Licenca = keyof typeof LICENCAS;
const licenca = z.enum(Object.keys(LICENCAS) as [Licenca, ...Licenca[]]).default('a-definir');

/** Fase e mês do cronograma: "Fase 2, Mês 3". Mês vazio = o cronograma não marca. */
const fase = z.enum(['1', '2']);

const acoes = defineCollection({
  loader: glob({ pattern: '**/[^_]*.md', base: './src/content/acoes' }),
  schema: z
    .object({
      titulo: z.string(),
      data: z.coerce.date(),
      resumo: z.string().max(240, 'O resumo deve ter até 240 caracteres.'),
      tipo: z.enum(Object.keys(TIPOS_ACAO) as [TipoAcao, ...TipoAcao[]]),
      // Preencha o subprojeto, o eixo ou os dois.
      subprojeto: reference('subprojetos').optional(),
      eixo: reference('eixos').optional(),
      municipio: z.string(), // só o município, NUNCA coordenadas (RNF06)
      capa: z.string().optional(),
      capa_alt: z.string().optional(),
      galeria: z.array(foto).default([]),
      destaque: z.boolean().default(false),
      exemplo: z.boolean().default(false), // true = ação fictícia do protótipo
    })
    .refine((a) => a.subprojeto || a.eixo, {
      message: 'Preencha o campo "subprojeto" ou o campo "eixo" (ou os dois).',
      path: ['subprojeto'],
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

/**
 * EIXOS do Complexo Científico do Sertão (RF01): as frentes de trabalho do
 * cronograma de entregas. Um arquivo por eixo.
 */
const eixos = defineCollection({
  loader: glob({ pattern: '**/[^_]*.md', base: './src/content/eixos' }),
  schema: z.object({
    titulo: z.string(),
    titulo_curto: z.string(),
    resumo: z.string(),
    ordem: z.number(),
    icone: z.string(),
    /** true = ainda sem atividades ou meses definidos (ex.: dança cigana, RF16) */
    em_definicao: z.boolean().default(false),
    responsaveis: z.array(z.string()).default([]), // nomes como em src/data/equipe.json
    objetivo_geral: z.string(),
    objetivos: z.array(z.string()).default([]),
    /** Atividades do cronograma, com fase e meses (ex.: meses: [1, 2, 3]) */
    atividades: z
      .array(z.object({ texto: z.string(), fase, meses: z.array(z.number().int().min(1).max(6)).default([]) }))
      .default([]),
    /** Produtos que o eixo entrega e onde ficam no site (RF02) */
    produtos: z
      .array(
        z.object({
          nome: z.string(),
          fase,
          mes: z.string().optional(), // ex.: "Mês 2" ou "Meses 3 a 6"
          situacao: z.enum(Object.keys(SITUACOES_PRODUTO) as [keyof typeof SITUACOES_PRODUTO, ...(keyof typeof SITUACOES_PRODUTO)[]]).default('a-confirmar'),
          link: z.string().optional(), // página do site onde o produto aparece
        }),
      )
      .default([]),
    capa: z.string().optional(),
    capa_alt: z.string().optional(),
    /** Mostra o botão "Peça uma oficina" (RF08) */
    pedido_oficina: z.boolean().default(false),
  }),
});

/** AGENDA (RF05): pré-evento, evento e pós-evento. */
const eventos = defineCollection({
  loader: glob({ pattern: '**/[^_]*.md', base: './src/content/eventos' }),
  schema: z.object({
    titulo: z.string(),
    resumo: z.string().max(240, 'O resumo deve ter até 240 caracteres.'),
    /** Deixe sem data enquanto ela não estiver marcada; use data_texto */
    inicio: z.coerce.date().optional(),
    fim: z.coerce.date().optional(),
    data_texto: z.string().optional(), // ex.: "[Data a confirmar — Fase 2, Mês 1 ou 2]"
    municipio: z.string(),
    local: z.string().optional(), // local público (auditório, praça). Nunca sítio de pesquisa.
    eixos: z.array(reference('eixos')).default([]),
    inscricao_url: z.string().optional(),
    inscricao_texto: z.string().optional(),
    programacao: z.array(z.object({ dia: z.string().optional(), hora: z.string().optional(), atividade: z.string() })).default([]),
    /** Pós-evento */
    fotos: z.array(foto).default([]),
    acao_relacionada: reference('acoes').optional(),
    capa: z.string().optional(),
    capa_alt: z.string().optional(),
    exemplo: z.boolean().default(false),
  }),
});

/** CURSOS FIC e capacitações (RF11). */
const cursos = defineCollection({
  loader: glob({ pattern: '**/[^_]*.md', base: './src/content/cursos' }),
  schema: z.object({
    titulo: z.string(),
    tipo: z.enum(['fic', 'capacitacao']).default('fic'),
    resumo: z.string(),
    carga_horaria: z.string(), // ex.: "40 horas" ou "[Carga horária]"
    fase,
    periodo: z.string(), // ex.: "Fase 2, Meses 2 a 5" até haver datas
    situacao: z.enum(['a-confirmar', 'previsto', 'inscricoes-abertas', 'em-andamento', 'encerrado']).default('previsto'),
    local: z.string(),
    publico: z.string(),
    vagas: z.string().optional(),
    responsavel: z.string(),
    ementa: z.array(z.string()).default([]),
    inscricao_url: z.string().optional(),
    certificado: z.string().optional(),
    material: reference('materiais').optional(), // ex.: e-book do curso
    ordem: z.number().default(0),
  }),
});

/** GALERIA DE MODELOS 3D (RF09) com link para o Tainacan (RF10). */
const modelos3d = defineCollection({
  loader: glob({ pattern: '**/[^_]*.md', base: './src/content/modelos3d' }),
  schema: z.object({
    titulo: z.string(),
    resumo: z.string().max(240, 'O resumo deve ter até 240 caracteres.'),
    tipo: z.enum(['fossil', 'icnofossil', 'artefato', 'replica']),
    /** Arquivo .glb em /public/modelos3d/ OU endereço de incorporação do Sketchfab */
    glb: z.string().optional(),
    sketchfab: z.string().optional(),
    poster: z.string().optional(), // imagem mostrada antes de carregar o modelo
    poster_alt: z.string().optional(),
    imagens: z.array(foto).default([]),
    /** Metadados do acervo */
    municipio: z.string(), // só o município (RNF06)
    periodo_geologico: z.string().optional(),
    dimensoes: z.string().optional(),
    tecnica: z.string().optional(), // ex.: "Fotogrametria (120 fotos)"
    software: z.string().optional(),
    data_digitalizacao: z.string().optional(),
    tombo: z.string().optional(), // nº de registro na coleção
    instituicao: z.string().optional(),
    tainacan_url: z.string().optional(),
    arquivo_impressao: z.string().optional(), // .stl ou .3mf para baixar e imprimir
    licenca,
    exemplo: z.boolean().default(false),
  }),
});

/** CATÁLOGO DOS ARTESÃOS (RF04) com a marca coletiva (RF15). */
const artesaos = defineCollection({
  loader: glob({ pattern: '**/[^_]*.md', base: './src/content/artesaos' }),
  schema: z.object({
    nome: z.string(),
    oficio: z.string(), // ex.: "Cerâmica", "Bordado", "Madeira"
    municipio: z.string(),
    foto: z.string().optional(),
    foto_alt: z.string().optional(),
    /** Só números, com DDD: 83999999999 */
    whatsapp: z
      .string()
      .regex(/^(\d{10,11}|)$/, 'WhatsApp: escreva só os números com DDD, ex.: 83999999999.')
      .optional(),
    instagram: z.string().optional(), // sem @
    marca_coletiva: z.boolean().default(false), // usa o selo "Sousa, a terra dos dinossauros"
    autorizacao_imagem: z.boolean().default(false), // termo assinado (RNF05)
    produtos: z
      .array(
        z.object({
          nome: z.string(),
          foto: z.string().optional(),
          foto_alt: z.string().optional(),
          preco: z.string().optional(), // ex.: "R$ 45,00" ou "Sob encomenda"
          descricao: z.string().optional(),
        }),
      )
      .default([]),
    ordem: z.number().default(0),
    exemplo: z.boolean().default(false),
  }),
});

/** BIBLIOTECA DE MATERIAIS para download (RF06). */
const materiais = defineCollection({
  loader: glob({ pattern: '**/[^_]*.md', base: './src/content/materiais' }),
  schema: z.object({
    titulo: z.string(),
    tipo: z.enum(['e-book', 'caderno', 'apostila', 'modelo-3d', 'outro']),
    resumo: z.string(),
    autoria: z.string(),
    eixo: reference('eixos').optional(),
    situacao: z.enum(['em-producao', 'disponivel']).default('em-producao'),
    previsao: z.string().optional(), // ex.: "Fase 2, Mês 3"
    arquivo: z.string().optional(), // PDF em /public/materiais/ ou link externo
    tamanho: z.string().optional(), // ex.: "4,2 MB"
    paginas: z.number().optional(),
    capa: z.string().optional(),
    capa_alt: z.string().optional(),
    licenca,
    ordem: z.number().default(0),
  }),
});

/** TOUR VIRTUAL: vídeos 360 dos sítios (RF03). Um arquivo JSON com todos. */
const videos360 = defineCollection({
  loader: file('src/data/videos-360.json'),
  schema: z.object({
    id: z.string(),
    titulo: z.string(),
    municipio: z.string(), // só o município (RNF06)
    descricao: z.string(),
    lote: z.enum(['1', '2']), // 1 = três primeiros sítios; 2 = demais
    /** Endereço do vídeo 360 no YouTube (https://www.youtube.com/watch?v=...) */
    youtube: z.string().default(''),
    legendas: z.boolean().default(false),
    duracao: z.string().optional(),
  }),
});

/** ESPAÇO DE PARCEIROS (RF17). */
export const CATEGORIAS_PARCERIA = {
  'poder-publico': 'Poder público',
  'empresas-turismo': 'Empresas de turismo',
  influenciadores: 'Influenciadores digitais',
  instituicoes: 'Instituições e coletivos',
} as const;
type CategoriaParceria = keyof typeof CATEGORIAS_PARCERIA;
const parcerias = defineCollection({
  loader: file('src/data/parcerias.json'),
  schema: z.object({
    id: z.string(),
    nome: z.string(),
    categoria: z.enum(Object.keys(CATEGORIAS_PARCERIA) as [CategoriaParceria, ...CategoriaParceria[]]),
    descricao: z.string(),
    municipio: z.string().optional(),
    url: z.string().default(''),
    instagram: z.string().default(''),
    logo: z.string().default(''),
  }),
});

export const collections = { acoes, subprojetos, eixos, eventos, cursos, modelos3d, artesaos, materiais, videos360, parcerias };
