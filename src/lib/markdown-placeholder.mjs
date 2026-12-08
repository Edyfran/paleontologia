/**
 * Plugin do Markdown (processador Sätteri do Astro 7): destaca todo texto
 * [entre colchetes] como placeholder, para ninguém publicar sem perceber
 * que falta conteúdo.
 */
const RE_PARTES = /(\[[^\]]+\])/g;
const RE_PH = /^\[[^\]]+\]$/;
const RE_TEM = /\[[^\]]+\]/;

export const placeholderMarkdown = {
  name: 'placeholder-colchetes',
  text(no, ctx) {
    if (!RE_TEM.test(no.value)) return;
    const partes = no.value
      .split(RE_PARTES)
      .filter(Boolean)
      .map((parte) =>
        RE_PH.test(parte)
          ? { type: 'element', tagName: 'span', properties: { className: ['ph'] }, children: [{ type: 'text', value: parte }] }
          : { type: 'text', value: parte },
      );
    ctx.replaceNode(no, partes);
  },
};
