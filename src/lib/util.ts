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
};

export type Acao = CollectionEntry<'acoes'>;
export type Subprojeto = CollectionEntry<'subprojetos'>;
