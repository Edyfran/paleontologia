// Fotos e vídeos em 360 graus. Nada pesado é baixado antes do toque, só uma
// mídia fica aberta por vez e só se desenha quando algo muda.
import {
  LinearFilter,
  Mesh,
  MeshBasicMaterial,
  PerspectiveCamera,
  Scene,
  SphereGeometry,
  SRGBColorSpace,
  Texture,
  VideoTexture,
  WebGLRenderer,
} from 'three';

const PASSO = Math.PI / 12;
const LIMITE = (85 * Math.PI) / 180;
const [FOV, FOV_MINIMO, FOV_MAXIMO] = [75, 30, 95];
// Do menos ao mais pesado, para a escolha inicial.
const PREFERENCIA = { leve: ['leve', '4k'], '4k': ['4k', 'leve'] };

const entre = (v, minimo, maximo) => Math.min(Math.max(v, minimo), maximo);
const relogio = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

/** A esfera por dentro, com o meio da imagem à frente e sem espelhar. */
function mostrador(quadro, titulo, avisar) {
  const desenhista = new WebGLRenderer({ antialias: true });
  const tela = desenhista.domElement;
  tela.tabIndex = 0;
  tela.setAttribute('role', 'img');
  tela.setAttribute('aria-label', `${titulo}. Use as setas para olhar em volta.`);
  quadro.prepend(tela);

  const cena = new Scene();
  const camera = new PerspectiveCamera(FOV, 1, 0.1, 100);
  camera.rotation.order = 'YXZ';
  const geometria = new SphereGeometry(10, 64, 32);
  geometria.scale(-1, 1, 1);
  geometria.rotateY(-Math.PI / 2);
  const material = new MeshBasicMaterial({ color: 0x000000 });
  cena.add(new Mesh(geometria, material));

  let olharY = 0;
  let olharX = 0;
  let pedido = 0;
  let textura = null;
  // Realidade virtual: a sessão aberta, e se esta visão já foi solta.
  let sessao = null;
  let entrando = false;
  let solto = false;
  const desenhar = () => {
    // Nos óculos, quem desenha é o laço da sessão.
    if (sessao) return;
    pedido ||= requestAnimationFrame(() => {
      pedido = 0;
      camera.rotation.set(olharX, -olharY, 0);
      desenhista.render(cena, camera);
    });
  };
  const girar = (lado, cima) => {
    olharY = (olharY + lado) % (2 * Math.PI);
    olharX = entre(olharX + cima, -LIMITE, LIMITE);
    // Para quem testa e para quem precisar saber para onde se olha.
    tela.dataset.olhar = `${Math.round((olharY * 180) / Math.PI)},${Math.round((olharX * 180) / Math.PI)}`;
    desenhar();
  };
  const aproximar = (fator) => {
    camera.fov = entre(camera.fov * fator, FOV_MINIMO, FOV_MAXIMO);
    camera.updateProjectionMatrix();
    desenhar();
  };

  const ajustar = () => {
    const { clientWidth: largura, clientHeight: altura } = quadro;
    // Nos óculos o tamanho é o deles e não muda.
    if (!largura || !altura || solto || desenhista.xr.isPresenting) return;
    desenhista.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    desenhista.setSize(largura, altura, false);
    camera.aspect = largura / altura;
    camera.updateProjectionMatrix();
    desenhar();
  };
  const observador = new ResizeObserver(ajustar);
  observador.observe(quadro);
  ajustar();

  // Um dedo ou o mouse giram; dois dedos aproximam.
  const dedos = new Map();
  const distancia = () => {
    const [a, b] = [...dedos.values()];
    return Math.hypot(a.x - b.x, a.y - b.y);
  };
  tela.addEventListener('pointerdown', (e) => {
    tela.setPointerCapture(e.pointerId);
    dedos.set(e.pointerId, { x: e.clientX, y: e.clientY });
  });
  tela.addEventListener('pointermove', (e) => {
    const antes = dedos.get(e.pointerId);
    if (!antes) return;
    const afastamento = dedos.size === 2 ? distancia() : 0;
    dedos.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (dedos.size === 2) {
      aproximar(afastamento / (distancia() || 1));
    } else if (dedos.size === 1) {
      // A imagem acompanha o dedo.
      const porPixel = (camera.fov * Math.PI) / 180 / tela.clientHeight;
      girar((antes.x - e.clientX) * porPixel, (e.clientY - antes.y) * porPixel);
    }
  });
  for (const fim of ['pointerup', 'pointercancel']) {
    tela.addEventListener(fim, (e) => dedos.delete(e.pointerId));
  }
  tela.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault();
      aproximar(e.deltaY > 0 ? 1.08 : 0.92);
    },
    { passive: false },
  );
  const acoes = {
    esquerda: () => girar(-PASSO, 0),
    direita: () => girar(PASSO, 0),
    cima: () => girar(0, PASSO),
    baixo: () => girar(0, -PASSO),
    aproximar: () => aproximar(0.85),
    afastar: () => aproximar(1.18),
  };
  const TECLAS = {
    ArrowLeft: 'esquerda',
    ArrowRight: 'direita',
    ArrowUp: 'cima',
    ArrowDown: 'baixo',
    '+': 'aproximar',
    '=': 'aproximar',
    '-': 'afastar',
  };
  tela.addEventListener('keydown', (e) => {
    const acao = TECLAS[e.key];
    if (!acao || e.ctrlKey || e.metaKey || e.altKey) return;
    e.preventDefault();
    acoes[acao]();
  });
  tela.addEventListener('webglcontextlost', () => avisar('O desenho 360 parou. Feche e abra de novo.'));
  girar(0, 0);

  // A pessoa fica no centro da esfera: o referencial "local" nasce na cabeça.
  async function entrar() {
    if (sessao || entrando) return;
    entrando = true;
    let nova;
    try {
      nova = await navigator.xr.requestSession('immersive-vr');
      if (solto) return void nova.end();
      const { fov } = camera;
      desenhista.xr.enabled = true;
      desenhista.xr.setReferenceSpaceType('local');
      nova.addEventListener('end', () => {
        sessao = null;
        desenhista.setAnimationLoop(null);
        desenhista.xr.enabled = false;
        if (solto) return;
        // O WebXR mexe na câmera: a visão na tela volta como estava.
        camera.position.set(0, 0, 0);
        camera.fov = fov;
        camera.zoom = 1;
        ajustar();
      });
      await desenhista.xr.setSession(nova);
      sessao = nova;
      cancelAnimationFrame(pedido);
      pedido = 0;
      desenhista.setAnimationLoop(() => desenhista.render(cena, camera));
    } catch (erro) {
      nova?.end().catch(() => {});
      throw erro;
    } finally {
      entrando = false;
    }
  }

  function descartar() {
    textura?.dispose();
    material.dispose();
    geometria.dispose();
    desenhista.dispose();
    desenhista.forceContextLoss();
  }

  return {
    acoes,
    desenhar,
    entrar,
    // Depois de uma busca com o vídeo parado: o quadro novo precisa subir.
    atualizar() {
      if (textura) textura.needsUpdate = true;
      desenhar();
    },
    textura_maxima: desenhista.getContext().getParameter(desenhista.getContext().MAX_TEXTURE_SIZE),
    usar(nova) {
      textura?.dispose();
      textura = nova;
      textura.colorSpace = SRGBColorSpace;
      textura.minFilter = LinearFilter;
      textura.generateMipmaps = false;
      material.map = textura;
      material.color.set(0xffffff);
      material.needsUpdate = true;
      desenhar();
    },
    soltar() {
      solto = true;
      cancelAnimationFrame(pedido);
      observador.disconnect();
      desenhista.setAnimationLoop(null);
      // O three ainda usa o contexto enquanto a sessão fecha.
      if (sessao) sessao.end().catch(() => {}).finally(descartar);
      else descartar();
      tela.remove();
    },
  };
}

function abrirFoto(item, visao, avisar) {
  const imagem = new Image();
  let fechada = false;
  imagem.onload = () => {
    if (fechada) return;
    let fonte = imagem;
    const maximo = visao.textura_maxima;
    if (imagem.naturalWidth > maximo) {
      fonte = document.createElement('canvas');
      fonte.width = maximo;
      fonte.height = Math.round((imagem.naturalHeight * maximo) / imagem.naturalWidth);
      fonte.getContext('2d').drawImage(imagem, 0, 0, fonte.width, fonte.height);
    }
    const textura = new Texture(fonte);
    textura.needsUpdate = true;
    visao.usar(textura);
    avisar('');
  };
  imagem.onerror = () => !fechada && avisar('Não foi possível abrir a foto. Feche e tente de novo.');
  avisar('Carregando a foto...');
  imagem.src = item.dataset.foto;
  return () => {
    fechada = true;
    imagem.removeAttribute('src');
  };
}

/** O que o aparelho diz sobre uma versão: false só quando ele diz que não. */
async function toca(video, versao, maximo) {
  if (versao.largura > maximo || versao.altura > maximo) return false;
  const tipo = `video/mp4; codecs="${versao.codec}"`;
  if (!video.canPlayType(tipo)) return false;
  // Sem o perfil e o nível no nome, a pergunta detalhada não vale.
  if (!versao.codec.includes('.') || !navigator.mediaCapabilities) return true;
  try {
    const resposta = await navigator.mediaCapabilities.decodingInfo({
      type: 'file',
      video: {
        contentType: tipo,
        width: versao.largura,
        height: versao.altura,
        bitrate: Math.max(Math.round((versao.bytes * 8) / (versao.duracao || 60)), 1),
        framerate: 30,
      },
    });
    return resposta.supported;
  } catch {
    return true;
  }
}

function abrirVideo(item, visao, avisar, raiz) {
  const versoes = JSON.parse(document.getElementById(item.dataset.versoes).textContent);
  const [controles, tocar, som, posicao, tempo, qualidade] = [
    '[data-do-video]',
    '[data-tocar]',
    '[data-som]',
    '[data-posicao]',
    '[data-tempo]',
    '[data-qualidade]',
  ].map((seletor) => raiz.querySelector(seletor));
  const video = document.createElement('video');
  video.playsInline = true;
  video.preload = 'auto';
  let fechado = false;
  let atual = null;
  let quadros = 0;
  let demora = 0;
  let paradas = 0;
  let retomar = null;
  controles.hidden = false;

  const animar = () => {
    visao.desenhar();
    quadros = video.paused ? 0 : requestAnimationFrame(animar);
  };

  function escolher(versao, continuar) {
    atual = versao;
    qualidade.value = versao.classe;
    retomar = continuar;
    paradas = 0;
    avisar('Carregando o vídeo...');
    video.src = versao.url;
    visao.usar(new VideoTexture(video));
    video.load();
  }

  function marcar(versao, opcao) {
    versao.nao_toca = true;
    opcao.disabled = true;
    opcao.textContent = `${versao.nome} (não toca neste aparelho)`;
  }

  const nada = () => {
    avisar('Este aparelho não consegue tocar este vídeo. Tente em um computador ou em outro navegador.');
    controles.hidden = true;
    raiz.querySelector('[data-quadro] canvas').hidden = true;
  };

  video.addEventListener('loadedmetadata', () => {
    if (retomar?.instante) video.currentTime = retomar.instante;
  });
  video.addEventListener('loadeddata', () => {
    avisar('');
    visao.atualizar();
    // Se o navegador não deixar começar sozinho, o botão "Tocar" fica.
    if (retomar?.tocando) video.play().catch(() => {});
  });
  video.addEventListener('seeked', () => visao.atualizar());
  video.addEventListener('play', () => {
    tocar.textContent = 'Pausar';
    quadros ||= requestAnimationFrame(animar);
  });
  video.addEventListener('pause', () => {
    tocar.textContent = 'Tocar';
  });
  video.addEventListener('timeupdate', () => {
    const total = video.duration || atual.duracao || 0;
    posicao.value = total ? (video.currentTime * 1000) / total : 0;
    tempo.textContent = `${relogio(video.currentTime)} de ${relogio(total)}`;
    posicao.setAttribute('aria-valuetext', tempo.textContent);
  });
  const lenta = () => {
    avisar('A rede não está acompanhando. Escolha uma qualidade menor.');
  };
  video.addEventListener('waiting', () => {
    if (video.seeking || video.currentTime === 0) return;
    paradas += 1;
    clearTimeout(demora);
    if (paradas >= 3) lenta();
    else demora = setTimeout(lenta, 4000);
  });
  video.addEventListener('playing', () => {
    clearTimeout(demora);
    if (paradas < 3) avisar('');
  });
  video.addEventListener('error', () => {
    if (fechado || !atual) return;
    const opcao = [...qualidade.options].find((o) => o.value === atual.classe);
    if (video.error?.code === 2) {
      avisar('A conexão caiu. Feche e abra o vídeo de novo.');
      return;
    }
    marcar(atual, opcao);
    if (versoes.every((v) => v.nao_toca)) nada();
    else avisar('Esta qualidade não toca neste aparelho. Escolha outra.');
  });

  tocar.onclick = () => {
    if (video.paused) video.play().catch(() => avisar('O navegador não deixou tocar.'));
    else video.pause();
  };
  som.onclick = () => {
    video.muted = !video.muted;
    som.textContent = video.muted ? 'Ligar o som' : 'Tirar o som';
  };
  posicao.oninput = () => {
    if (video.duration) video.currentTime = (posicao.value * video.duration) / 1000;
  };
  qualidade.onchange = () => {
    const versao = versoes.find((v) => v.classe === qualidade.value);
    // O olhar fica: só o arquivo muda.
    const tocando = atual ? !video.paused : true;
    escolher(versao, { instante: atual ? video.currentTime : 0, tocando });
  };

  (async () => {
    const opcoes = versoes.map((v) => new Option(v.nome, v.classe));
    qualidade.replaceChildren(...opcoes);
    const possiveis = await Promise.all(versoes.map((v) => toca(video, v, visao.textura_maxima)));
    if (fechado) return;
    versoes.forEach((v, i) => possiveis[i] || marcar(v, opcoes[i]));
    const usaveis = versoes.filter((v) => !v.nao_toca);
    if (!usaveis.length) return nada();
    const pequeno = window.matchMedia('(max-width: 768px)').matches || navigator.connection?.saveData;
    // O 8K só abre sozinho quando é a única versão.
    const escolhida =
      versoes.length === 1
        ? usaveis[0]
        : PREFERENCIA[pequeno ? 'leve' : '4k']
            .map((classe) => usaveis.find((v) => v.classe === classe))
            .find(Boolean);
    if (escolhida) return escolher(escolhida, { instante: 0, tocando: true });
    qualidade.prepend(new Option('Escolha...', ''));
    qualidade.value = '';
    avisar('Neste aparelho só o 8K toca. Escolha-o em "Qualidade" se quiser.');
  })();

  return () => {
    fechado = true;
    clearTimeout(demora);
    cancelAnimationFrame(quadros);
    video.pause();
    video.removeAttribute('src');
    video.load();
  };
}

/** O botão só existe onde há óculos (e por HTTPS, sem o que não há navigator.xr). */
async function oferecerOculos(raiz, visao, avisar) {
  const aceita = await navigator.xr?.isSessionSupported('immersive-vr').catch(() => false);
  if (!aceita || !raiz.isConnected) return;
  const botao = document.createElement('button');
  botao.type = 'button';
  botao.className = 'btn btn-primary';
  botao.textContent = 'Ver nos óculos';
  botao.addEventListener('click', () => {
    visao.entrar().then(
      () => avisar(''),
      () => avisar('Não foi possível entrar na realidade virtual.'),
    );
  });
  raiz.querySelector('[data-acao=cheia]').before(botao);
}

function iniciar(modelo) {
  const itens = document.querySelectorAll('[data-midia]');
  const teste = document.createElement('canvas').getContext('webgl2');
  if (!teste) {
    document.querySelector('[data-sem-webgl]').hidden = false;
    return;
  }
  teste.getExtension('WEBGL_lose_context')?.loseContext();
  let fecharAberta = null;
  let aberta = null;

  function abrir(item) {
    fecharAberta?.();
    aberta = item;
    const botao = item.querySelector('[data-abrir]');
    const raiz = modelo.content.firstElementChild.cloneNode(true);
    item.querySelector('[data-lugar]').append(raiz);
    botao.hidden = true;
    const estado = raiz.querySelector('[data-estado]');
    const avisar = (texto) => {
      estado.textContent = texto;
      estado.hidden = !texto;
    };
    let visao;
    try {
      visao = mostrador(raiz.querySelector('[data-quadro]'), item.dataset.titulo, avisar);
    } catch {
      avisar('Não foi possível desenhar em 360 graus neste aparelho.');
      return;
    }
    const soltarMidia = (item.dataset.midia === 'video' ? abrirVideo : abrirFoto)(item, visao, avisar, raiz);

    const cheia = raiz.querySelector('[data-acao=cheia]');
    const rotulo = () => {
      const sim = document.fullscreenElement === raiz || raiz.classList.contains('cheia');
      cheia.textContent = sim ? 'Sair da tela cheia' : 'Tela cheia';
    };
    document.addEventListener('fullscreenchange', rotulo);
    const alternar = () => {
      if (document.fullscreenElement) return document.exitFullscreen();
      if (raiz.classList.contains('cheia')) raiz.classList.remove('cheia');
      else if (raiz.requestFullscreen) return raiz.requestFullscreen();
      else raiz.classList.add('cheia');
      rotulo();
    };
    const sair = (e) => {
      if (e.key !== 'Escape') return;
      raiz.classList.remove('cheia');
      rotulo();
    };
    document.addEventListener('keydown', sair);

    const fechar = () => {
      fecharAberta = null;
      aberta = null;
      document.removeEventListener('fullscreenchange', rotulo);
      document.removeEventListener('keydown', sair);
      if (document.fullscreenElement === raiz) document.exitFullscreen();
      soltarMidia();
      visao.soltar();
      raiz.remove();
      botao.hidden = false;
    };
    fecharAberta = fechar;

    for (const controle of raiz.querySelectorAll('[data-acao]')) {
      const { acao } = controle.dataset;
      controle.addEventListener('click', () => {
        if (acao === 'fechar') {
          fechar();
          botao.focus();
        } else if (acao === 'cheia') alternar();
        else visao.acoes[acao]();
      });
    }
    if (item.dataset.midia === 'foto') oferecerOculos(raiz, visao, avisar);
    raiz.querySelector('canvas').focus({ preventScroll: true });
    raiz.scrollIntoView({ block: 'nearest' });
  }

  for (const item of itens) {
    const botao = item.querySelector('[data-abrir]');
    botao.hidden = false;
    botao.addEventListener('click', () => abrir(item));
  }

  // Quem vem do cartão do mapa já escolheu a mídia: ela abre sem outro toque.
  const abrirDoEndereco = () => {
    if (!/^#midia-[0-9a-f]{32}$/.test(location.hash)) return;
    const item = document.getElementById(location.hash.slice(1));
    if (item?.dataset.midia && item !== aberta) abrir(item);
  };
  window.addEventListener('hashchange', abrirDoEndereco);
  abrirDoEndereco();
}

const modelo = document.getElementById('visao');
if (modelo) iniciar(modelo);
