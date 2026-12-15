import { getCollection, type CollectionEntry } from 'astro:content';

/** Divide um texto em pedaços normais e pedaços [entre colchetes] (placeholders). */
export function partesTexto(texto: string): { texto: string; ph: boolean }[] {
  return texto
    .split(/(\[[^\]]+\])/g)
    .filter(Boolean)
    .map((p) => ({ texto: p, ph: /^\[[^\]]+\]$/.test(p) }));
}

export const temPlaceholder = (texto?: string) => !!texto && /\[[^\]]+\]/.test(texto);

const fmtData = new Intl.DateTimeFormat('pt-BR', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
const fmtCurta = new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: 'short', timeZone: 'UTC' });

export const formatarData = (d: Date) => fmtData.format(d);
export const formatarDataCurta = (d: Date) => fmtCurta.format(d).replace('.', '');
export const dataISO = (d: Date) => d.toISOString().slice(0, 10);

/** Todas as ações, da mais nova para a mais antiga. */
export async function acoesOrdenadas() {
  const acoes = await getCollection('acoes');
  return acoes.sort((a, b) => b.data.data.valueOf() - a.data.data.valueOf());
}

export async function subprojetosOrdenados() {
  const subprojetos = await getCollection('subprojetos');
  return subprojetos.sort((a, b) => a.data.ordem - b.data.ordem);
}

/** Tema da ilustração provisória de cada tipo de ação (enquanto não há fotos). */
export const temaPorTipo: Record<string, 'pegadas' | 'estratos' | 'caatinga' | 'laboratorio' | 'escola' | 'museu'> = {
  campo: 'pegadas',
  laboratorio: 'laboratorio',
  oficina: 'escola',
  palestra: 'caatinga',
  escola: 'escola',
  exposicao: 'museu',
  defesa: 'estratos',
  'material-didatico': 'pegadas',
  'roda-de-conversa': 'caatinga',
  feira: 'museu',
  'impressao-3d': 'laboratorio',
  curso: 'escola',
  'educacao-ambiental': 'caatinga',
};

export type Acao = CollectionEntry<'acoes'>;
export type Subprojeto = CollectionEntry<'subprojetos'>;

/* ==========================================================================
   Complexo Científico do Sertão (cronograma de entregas)
   ========================================================================== */

export type Eixo = CollectionEntry<'eixos'>;
export type Evento = CollectionEntry<'eventos'>;

export async function eixosOrdenados() {
  const eixos = await getCollection('eixos');
  return eixos.sort((a, b) => a.data.ordem - b.data.ordem);
}

/** Momento do evento na data da publicação do site (RF05). */
export type MomentoEvento = 'sem-data' | 'pre' | 'durante' | 'pos';
export function momentoEvento(e: Evento['data'], hoje = new Date()): MomentoEvento {
  if (!e.inicio) return 'sem-data';
  const fim = e.fim ?? e.inicio;
  const dia = (d: Date) => d.toISOString().slice(0, 10);
  const h = dia(hoje);
  if (h < dia(e.inicio)) return 'pre';
  if (h > dia(fim)) return 'pos';
  return 'durante';
}
export const ROTULO_MOMENTO: Record<MomentoEvento, string> = {
  'sem-data': 'Data a confirmar',
  pre: 'Próximo evento',
  durante: 'Acontecendo agora',
  pos: 'Já aconteceu',
};

/** "15 a 17 de março de 2027", "15 de março de 2027" ou o texto provisório. */
export function periodoEvento(e: Evento['data']) {
  if (!e.inicio) return e.data_texto ?? '[Data a confirmar]';
  if (!e.fim || dataISO(e.fim) === dataISO(e.inicio)) return formatarData(e.inicio);
  const mesmoMes = e.inicio.getUTCMonth() === e.fim.getUTCMonth() && e.inicio.getUTCFullYear() === e.fim.getUTCFullYear();
  return mesmoMes ? `${e.inicio.getUTCDate()} a ${formatarData(e.fim)}` : `${formatarData(e.inicio)} a ${formatarData(e.fim)}`;
}

/** Link de conversa no WhatsApp com mensagem pronta (RF04). */
export function linkWhatsApp(numero: string, texto: string) {
  return `https://wa.me/55${numero.replace(/\D/g, '')}?text=${encodeURIComponent(texto)}`;
}

/** Código do vídeo a partir de um link do YouTube (watch, youtu.be, embed ou shorts). */
export function idYouTube(url?: string) {
  if (!url) return '';
  const m = url.match(/(?:youtu\.be\/|v=|embed\/|shorts\/|live\/)([\w-]{11})/);
  return m ? m[1] : '';
}

/** Endereço de incorporação sem cookies, com legendas ligadas quando existirem. */
export function embedYouTube(url: string, { legendas = false } = {}) {
  const id = idYouTube(url);
  const p = new URLSearchParams({ autoplay: '1', rel: '0', modestbranding: '1', hl: 'pt-BR' });
  if (legendas) p.set('cc_load_policy', '1'), p.set('cc_lang_pref', 'pt');
  return id ? `https://www.youtube-nocookie.com/embed/${id}?${p}` : '';
}

/** "Meses 1 a 5", "Meses 2 e 4", "Mês 3" ou "Mês não definido". */
export function textoMeses(meses: number[]) {
  if (!meses.length) return 'Mês não definido no cronograma';
  const m = [...meses].sort((a, b) => a - b);
  if (m.length === 1) return `Mês ${m[0]}`;
  const seguidos = m.every((v, i) => i === 0 || v === m[i - 1] + 1);
  if (seguidos) return `Meses ${m[0]} a ${m[m.length - 1]}`;
  return `Meses ${m.slice(0, -1).join(', ')} e ${m[m.length - 1]}`;
}

/**
 * Rótulo de um mês do cronograma. Com a data de início da fase em src/config.ts,
 * vira mês do calendário ("mar/2027"); sem ela, fica "Mês 3".
 */
const fmtMes = new Intl.DateTimeFormat('pt-BR', { month: 'short', year: 'numeric', timeZone: 'UTC' });
export function rotuloMes(inicioFase: string, mes: number) {
  if (!inicioFase) return `Mês ${mes}`;
  const d = new Date(`${inicioFase}T00:00:00Z`);
  d.setUTCMonth(d.getUTCMonth() + mes - 1);
  return fmtMes.format(d).replace('.', '').replace(' de ', '/');
}

/** Pessoa da equipe pelo nome (para ligar responsáveis à página Equipe). */
export function slugNome(nome: string) {
  return nome.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\[.*?\]/g, '').trim().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
}

export const TIPOS_MODELO = {
  fossil: 'Fóssil',
  icnofossil: 'Pegada ou icnofóssil',
  artefato: 'Artefato arqueológico',
  replica: 'Réplica',
} as const;

export const SITUACOES_CURSO = {
  'a-confirmar': 'Situação a confirmar',
  previsto: 'Previsto',
  'inscricoes-abertas': 'Inscrições abertas',
  'em-andamento': 'Em andamento',
  encerrado: 'Encerrado',
} as const;

/**
 * Nome curto do subprojeto ou do eixo de cada ação, para os selos dos cartões.
 * Uso: const rotulo = await rotulosAcoes(); rotulo(acao)
 */
export async function rotulosAcoes() {
  const [subs, eixos] = await Promise.all([getCollection('subprojetos'), getCollection('eixos')]);
  const nomeSub = Object.fromEntries(subs.map((s) => [s.id, s.data.titulo_curto]));
  const nomeEixo = Object.fromEntries(eixos.map((e) => [e.id, e.data.titulo_curto]));
  return (a: Acao) => (a.data.subprojeto ? nomeSub[a.data.subprojeto.id] : a.data.eixo ? nomeEixo[a.data.eixo.id] : undefined);
}
