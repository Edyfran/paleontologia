/**
 * Textos fixos da interface (menu, botões, rodapé).
 * Para traduzir: preencha "en" e "es" com as mesmas chaves de "pt".
 * O que faltar em inglês ou espanhol aparece em português.
 */
export const idiomas = {
  pt: { rotulo: 'PT', nome: 'Português', inicio: '/' },
  en: { rotulo: 'EN', nome: 'English', inicio: '/en/' },
  es: { rotulo: 'ES', nome: 'Español', inicio: '/es/' },
} as const;

export type Idioma = keyof typeof idiomas;

export const ui = {
  pt: {
    'site.nome': 'Bacia do Rio do Peixe',
    'site.subnome': 'Patrimônio geopaleontológico e arqueológico',
    'site.titulo': 'Pesquisa e Preservação do Patrimônio Geopaleontológico e Arqueológico da Bacia do Rio do Peixe',
    'site.descricao':
      'Projeto da UFPB, do IF Sertão PB e da UFCG, financiado pela SECTIES-PB, para pesquisar, preservar e divulgar os fósseis e registros arqueológicos da Bacia do Rio do Peixe, na Paraíba.',
    'nav.inicio': 'Início',
    'nav.sobre': 'Sobre',
    'nav.subprojetos': 'Subprojetos',
    'nav.complexo': 'Complexo Científico',
    'nav.agenda': 'Agenda',
    'nav.acoes': 'Ações e notícias',
    'nav.equipe': 'Equipe',
    'nav.vale': 'Visite o Vale',
    'nav.contato': 'Contato',
    'nav.menu': 'Menu',
    'nav.fechar': 'Fechar menu',
    'nav.principal': 'Menu principal',
    'nav.idioma': 'Idioma',
    'a11y.pular': 'Pular para o conteúdo',
    'rodape.realizacao': 'Realização e apoio',
    'rodape.projeto': 'Um projeto financiado pela SECTIES-PB, com equipes da UFPB, do IF Sertão PB e da UFCG.',
    'rodape.sitios': 'Para proteger os sítios de pesquisa, este site nunca mostra a localização deles: só o município.',
  },
  en: {
    'nav.inicio': 'Home',
    'nav.sobre': 'About',
    'nav.subprojetos': 'Subprojects',
    'nav.complexo': 'Scientific Complex',
    'nav.agenda': 'Events',
    'nav.acoes': 'News',
    'nav.equipe': 'Team',
    'nav.vale': 'Visit the Valley',
    'nav.contato': 'Contact',
    'a11y.pular': 'Skip to content',
  },
  es: {
    'nav.inicio': 'Inicio',
    'nav.sobre': 'Sobre',
    'nav.subprojetos': 'Subproyectos',
    'nav.complexo': 'Complejo Científico',
    'nav.agenda': 'Agenda',
    'nav.acoes': 'Noticias',
    'nav.equipe': 'Equipo',
    'nav.vale': 'Visita el Valle',
    'nav.contato': 'Contacto',
    'a11y.pular': 'Ir al contenido',
  },
} as const;

type Chave = keyof (typeof ui)['pt'];

export function useTraducao(lang: Idioma = 'pt') {
  return (chave: Chave): string => (ui[lang] as Record<string, string>)[chave] ?? ui.pt[chave];
}

export function idiomaDaUrl(url: URL): Idioma {
  const [, primeiro] = url.pathname.split('/');
  return primeiro in idiomas ? (primeiro as Idioma) : 'pt';
}

export const menu = [
  { href: '/', chave: 'nav.inicio' },
  { href: '/sobre', chave: 'nav.sobre' },
  { href: '/subprojetos', chave: 'nav.subprojetos' },
  { href: '/complexo-cientifico', chave: 'nav.complexo' },
  { href: '/acoes', chave: 'nav.acoes' },
  { href: '/agenda', chave: 'nav.agenda' },
  { href: '/equipe', chave: 'nav.equipe' },
  { href: '/visite-o-vale', chave: 'nav.vale' },
  { href: '/contato', chave: 'nav.contato' },
] as const;
