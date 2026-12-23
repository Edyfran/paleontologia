// Tela de borrar: toque nos rostos, pincel (mouse, dedo e teclado) e "Desfazer".
// Só monta as escolhas. Quem borra é o servidor, e o que está desenhado aqui é
// exatamente o que vai no formulário.
const SVG = 'http://www.w3.org/2000/svg';
// Os mesmos limites do servidor (acoes/forms.py).
const TRACOS = 100;
const PONTOS_POR_TRACO = 500;
const PONTOS = 5000;
const ALVO = 22; // metade do menor alvo de toque, em pixels da tela
const CHEIO = 'O pincel chegou ao limite. Confirme a foto e pinte o resto depois.';

const entre0e1 = (v) => Math.round(Math.min(1, Math.max(0, v)) * 10000) / 10000;

function lerTracos(texto) {
  try {
    const lista = JSON.parse(texto);
    return Array.isArray(lista) ? lista : [];
  } catch {
    return [];
  }
}

function iniciar(form) {
  const achar = (seletor) => form.querySelector(seletor);
  const quadro = achar('[data-quadro]');
  const camada = achar('[data-camada]');
  const grupo = achar('[data-tracos]');
  const cursor = achar('[data-cursor]');
  const aviso = achar('[data-aviso]');
  const dica = achar('[data-dica]');
  const tamanho = achar('[data-tamanho]');
  const desfazer = achar('[data-desfazer]');
  const modos = form.querySelectorAll('[data-modo]');
  const campo = form.elements.tracos;
  const largura = Number(form.dataset.largura);
  const altura = Number(form.dataset.altura);
  const maior = Math.max(largura, altura);

  const tracos = lerTracos(campo.value);
  // Quantos traços cada gesto criou: "Desfazer" tira um gesto inteiro.
  const gestos = tracos.map(() => 1);
  let pintando = false;
  let gesto = null;
  let posicao = [0.5, 0.5];

  const raio = () => Number(tamanho.value) / 1000;
  const total = () => tracos.reduce((soma, t) => soma + t.pontos.length, 0);
  const avisar = (texto) => {
    aviso.textContent = texto;
  };
  const cheio = () => {
    avisar(CHEIO);
    dica.textContent = CHEIO;
  };

  function desenharTraco(traco) {
    const linha = document.createElementNS(SVG, 'polyline');
    const pontos = traco.pontos.length > 1 ? traco.pontos : [traco.pontos[0], traco.pontos[0]];
    linha.setAttribute('points', pontos.map(([x, y]) => `${x * largura},${y * altura}`).join(' '));
    linha.setAttribute('stroke-width', traco.raio * maior * 2);
    return linha;
  }

  function guardar() {
    campo.value = JSON.stringify(tracos);
    grupo.replaceChildren(...tracos.map(desenharTraco));
    desfazer.disabled = !gestos.length;
  }

  // O gesto

  function novoTraco(ponto) {
    if (tracos.length >= TRACOS || total() >= PONTOS) {
      cheio();
      return false;
    }
    tracos.push({ pontos: [ponto], raio: raio() });
    return true;
  }

  function comecar(ponto, id) {
    if (!novoTraco(ponto)) return;
    gesto = { id, tracos: 1 };
    gestos.push(1);
    guardar();
  }

  function continuar(ponto, ultimo = false) {
    let traco = tracos.at(-1);
    const [x, y] = traco.pontos.at(-1);
    const andou = Math.hypot((ponto[0] - x) * largura, (ponto[1] - y) * altura);
    if (!andou || (!ultimo && andou < (traco.raio * maior) / 4)) return;
    if (traco.pontos.length >= PONTOS_POR_TRACO) {
      // Traço longo: segue em outro, a partir do mesmo lugar.
      if (!novoTraco([x, y])) return;
      gesto.tracos += 1;
      gestos[gestos.length - 1] += 1;
      traco = tracos.at(-1);
    }
    if (total() >= PONTOS) {
      cheio();
      return;
    }
    traco.pontos.push(ponto);
    guardar();
  }

  function voltar() {
    const quantos = gestos.pop();
    if (!quantos) return;
    tracos.splice(-quantos);
    gesto = null;
    guardar();
    avisar('Último traço desfeito.');
  }

  // O círculo que mostra o tamanho e o lugar

  function mostrarCursor(ponto) {
    posicao = ponto;
    cursor.setAttribute('cx', ponto[0] * largura);
    cursor.setAttribute('cy', ponto[1] * altura);
    cursor.setAttribute('r', raio() * maior);
    cursor.setAttribute('visibility', 'visible');
  }
  const esconderCursor = () => cursor.setAttribute('visibility', 'hidden');

  function doEvento(evento) {
    const caixa = camada.getBoundingClientRect();
    return [
      entre0e1((evento.clientX - caixa.left) / caixa.width),
      entre0e1((evento.clientY - caixa.top) / caixa.height),
    ];
  }

  quadro.addEventListener('pointerdown', (evento) => {
    if (!pintando) return;
    if (!evento.isPrimary) {
      // Segundo dedo é para ampliar: o começo de traço do primeiro não vale.
      if (gesto && tracos.at(-1).pontos.length < 8) voltar();
      gesto = null;
      return;
    }
    if (evento.button !== 0) return;
    evento.preventDefault();
    quadro.setPointerCapture(evento.pointerId);
    const ponto = doEvento(evento);
    mostrarCursor(ponto);
    comecar(ponto, evento.pointerId);
  });
  quadro.addEventListener('pointermove', (evento) => {
    if (!pintando || !evento.isPrimary) return;
    const ponto = doEvento(evento);
    mostrarCursor(ponto);
    if (gesto?.id === evento.pointerId) continuar(ponto);
  });
  quadro.addEventListener('pointerup', (evento) => {
    if (gesto?.id !== evento.pointerId) return;
    continuar(doEvento(evento), true);
    gesto = null;
    if (evento.pointerType !== 'mouse') esconderCursor();
    avisar('Traço aplicado.');
  });
  // O navegador tomou o gesto para si (ampliar a tela, por exemplo).
  quadro.addEventListener('pointercancel', (evento) => {
    if (gesto?.id === evento.pointerId) voltar();
    esconderCursor();
  });
  quadro.addEventListener('pointerleave', () => {
    if (!gesto && document.activeElement !== quadro) esconderCursor();
  });

  // Teclado

  const SETAS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

  function mudarTamanho(passos) {
    tamanho.value = Number(tamanho.value) + passos * 5;
    mostrarCursor(posicao);
    avisar(`Tamanho ${tamanho.value} de ${tamanho.max}.`);
  }

  quadro.addEventListener('keydown', (evento) => {
    if (evento.ctrlKey || evento.metaKey || evento.altKey) return;
    const seta = SETAS[evento.key];
    if (seta) {
      const passo = Math.max((raio() * maior) / 2, maior / 100) * (evento.shiftKey ? 4 : 1);
      mostrarCursor([
        entre0e1(posicao[0] + (seta[0] * passo) / largura),
        entre0e1(posicao[1] + (seta[1] * passo) / altura),
      ]);
      const [x, y] = posicao.map((v) => Math.round(v * 100));
      avisar(`Pincel a ${x}% da esquerda e ${y}% do topo.`);
    } else if (evento.key === 'Enter' || evento.key === ' ') {
      if (!evento.repeat) {
        mostrarCursor(posicao);
        comecar([...posicao], null);
        if (gesto) avisar('Borrão aplicado neste ponto.');
        gesto = null;
      }
    } else if (evento.key === '+' || evento.key === '=') {
      mudarTamanho(1);
    } else if (evento.key === '-') {
      mudarTamanho(-1);
    } else if (evento.key === 'Backspace' || evento.key === 'Delete') {
      voltar();
    } else {
      return;
    }
    evento.preventDefault();
  });
  quadro.addEventListener('focus', () => {
    if (quadro.matches(':focus-visible')) mostrarCursor(posicao);
  });
  quadro.addEventListener('blur', esconderCursor);
  form.addEventListener('keydown', (evento) => {
    if ((evento.ctrlKey || evento.metaKey) && evento.key === 'z' && !evento.target.matches('textarea')) {
      evento.preventDefault();
      voltar();
    }
  });

  tamanho.addEventListener('input', () => mostrarCursor(posicao));
  tamanho.addEventListener('keydown', (evento) => {
    // Enter no controle não pode confirmar a foto.
    if (evento.key === 'Enter') evento.preventDefault();
  });
  desfazer.addEventListener('click', voltar);

  // Rostos

  const caixaDe = (n) => achar(`[data-rosto="${n}"]`);
  const regioes = [...camada.querySelectorAll('[data-regiao]')];
  const seloDe = (n) => camada.querySelector(`[data-selo="${n}"]`);

  function pintarRosto(regiao) {
    const n = regiao.dataset.regiao;
    const marcado = caixaDe(n).checked;
    regiao.classList.toggle('marcado', marcado);
    seloDe(n).classList.toggle('marcado', marcado);
  }

  for (const regiao of regioes) {
    const n = regiao.dataset.regiao;
    const caixa = caixaDe(n);
    const rotulo = achar(`[data-caixa="${n}"]`);
    const destacar = (sim) => regiao.classList.toggle('destaque', sim);
    caixa.addEventListener('change', () => pintarRosto(regiao));
    caixa.addEventListener('focus', () => destacar(true));
    caixa.addEventListener('blur', () => destacar(false));
    rotulo.addEventListener('pointerenter', () => destacar(true));
    rotulo.addEventListener('pointerleave', () => destacar(false));
    pintarRosto(regiao);
  }

  // Toque em um rosto: vale o menor sob o dedo, com um alvo mínimo.
  quadro.addEventListener('click', (evento) => {
    if (pintando) return;
    const tela = camada.getBoundingClientRect();
    const escala = tela.width / largura;
    const [x, y] = doEvento(evento);
    const sob = regioes
      .map((regiao) => {
        const [cx, cy, rx, ry] = ['cx', 'cy', 'rx', 'ry'].map((a) => Number(regiao.getAttribute(a)));
        const dx = (x * largura - cx) / Math.max(rx, ALVO / escala);
        const dy = (y * altura - cy) / Math.max(ry, ALVO / escala);
        return { regiao, dentro: dx * dx + dy * dy <= 1, area: rx * ry };
      })
      .filter((r) => r.dentro)
      .sort((a, b) => a.area - b.area)[0];
    if (sob) caixaDe(sob.regiao.dataset.regiao).click();
  });

  // Modos

  function escolher(modo) {
    pintando = modo === 'pincel';
    quadro.classList.toggle('pintando', pintando);
    for (const botao of modos) {
      const ativo = botao.dataset.modo === modo;
      botao.setAttribute('aria-pressed', ativo);
      botao.classList.toggle('btn-primary', ativo);
      botao.classList.toggle('btn-outline', !ativo);
    }
    if (!pintando) esconderCursor();
    const toque = regioes.length
      ? 'Toque em um rosto para marcar ou desmarcar.'
      : 'O dedo rola a página.';
    dica.textContent = pintando
      ? 'Passe o dedo ou o mouse sobre o rosto. No celular, use dois dedos para ampliar e role a página fora da foto.'
      : `${toque} Para cobrir o que faltou, escolha o pincel.`;
  }
  for (const botao of modos) botao.addEventListener('click', () => escolher(botao.dataset.modo));

  quadro.tabIndex = 0;
  quadro.setAttribute('role', 'application');
  quadro.setAttribute(
    'aria-label',
    'Pincel de borrar. Setas movem o círculo, com Shift vão mais longe. Enter borra, mais e menos mudam o tamanho e Apagar desfaz.',
  );
  achar('[data-ferramentas]').hidden = false;
  form.classList.add('com-pincel');
  escolher(regioes.length ? 'rostos' : 'pincel');
  guardar();
}

document.querySelectorAll('[data-borrao]').forEach(iniciar);
