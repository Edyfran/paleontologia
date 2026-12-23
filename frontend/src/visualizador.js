// Mostra a versão leve do modelo na página dele. Só desenha quando algo muda.
import {
  DirectionalLight,
  DoubleSide,
  HemisphereLight,
  Mesh,
  MeshStandardMaterial,
  PerspectiveCamera,
  Scene,
  Vector3,
  WebGLRenderer,
} from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js';

const COR_DO_FOSSIL = 0xc9a777; // arenito escuro do tema
const PASSO = Math.PI / 8;
const ACIMA = new Vector3(0, 0, 1); // no STL de impressão, Z é para cima

function mostrar(raiz) {
  const quadro = raiz.querySelector('[data-quadro]');
  const estado = raiz.querySelector('[data-estado]');
  const botoes = raiz.querySelectorAll('[data-acao]');
  const avisar = (texto) => {
    estado.textContent = texto;
  };
  const habilitar = (sim) => botoes.forEach((botao) => (botao.disabled = !sim));
  raiz.hidden = false;

  let desenhista;
  try {
    desenhista = new WebGLRenderer({ antialias: true, alpha: true });
  } catch {
    avisar('Este navegador não mostra 3D (WebGL indisponível). Você ainda pode baixar o arquivo.');
    return;
  }
  const tela = desenhista.domElement;
  tela.setAttribute('role', 'img');
  tela.setAttribute('aria-label', raiz.dataset.nome);
  tela.className = 'block h-full w-full';
  quadro.prepend(tela);

  const cena = new Scene();
  const camera = new PerspectiveCamera(40, 1);
  camera.up.copy(ACIMA); // antes dos controles, que guardam o "para cima"
  const ceu = new HemisphereLight(0xffffff, 0x5b4a3e, 1.4);
  ceu.position.copy(ACIMA);
  // A luz principal anda com a câmera e vem de lado, para mostrar o relevo.
  const luz = new DirectionalLight(0xffffff, 1.8);
  camera.add(luz);
  cena.add(ceu, camera);

  const controles = new OrbitControls(camera, tela);
  controles.enablePan = false;
  // Os controles bloqueiam todo gesto; um dedo na vertical deve rolar a página.
  tela.style.touchAction = 'pan-y';

  let pedido = 0;
  const desenhar = () => {
    pedido ||= requestAnimationFrame(() => {
      pedido = 0;
      desenhista.render(cena, camera);
    });
  };
  controles.addEventListener('change', desenhar);

  const ajustar = () => {
    const { clientWidth: largura, clientHeight: altura } = quadro;
    if (!largura || !altura) return;
    desenhista.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    desenhista.setSize(largura, altura, false);
    camera.aspect = largura / altura;
    camera.updateProjectionMatrix();
    desenhar();
  };
  new ResizeObserver(ajustar).observe(quadro);
  ajustar();

  tela.addEventListener('webglcontextlost', () => {
    avisar('O desenho 3D (WebGL) parou. Recarregue a página para ver de novo.');
  });
  tela.addEventListener('webglcontextrestored', () => {
    avisar('');
    desenhar();
  });

  let raio = 1;
  const enquadrar = () => {
    const vertical = (camera.fov * Math.PI) / 360;
    const menor = Math.min(vertical, Math.atan(Math.tan(vertical) * camera.aspect));
    const distancia = (raio / Math.sin(menor)) * 1.05;
    camera.position.set(0.6, -1, 0.5).setLength(distancia);
    camera.near = distancia / 100;
    camera.far = distancia * 100;
    camera.updateProjectionMatrix();
    luz.position.set(-distancia, distancia, 0);
    controles.target.set(0, 0, 0);
    controles.minDistance = raio * 1.1;
    controles.maxDistance = distancia * 4;
    controles.update();
    desenhar();
  };

  const girar = (angulo) => camera.position.applyAxisAngle(ACIMA, angulo);
  // A câmera anda em um sentido e o modelo parece girar no outro: a frente dele
  // vai para a esquerda quando a câmera vai para a direita.
  const acoes = {
    esquerda: () => girar(PASSO),
    direita: () => girar(-PASSO),
    aproximar: () => camera.position.multiplyScalar(0.8),
    afastar: () => camera.position.multiplyScalar(1.25),
    inicio: enquadrar,
  };
  for (const botao of botoes) {
    botao.addEventListener('click', () => {
      acoes[botao.dataset.acao]();
      controles.update();
      desenhar();
    });
  }

  new STLLoader().load(
    raiz.dataset.modelo,
    (geometria) => {
      geometria.center();
      geometria.computeBoundingSphere();
      raio = geometria.boundingSphere.radius || 1;
      // Sombreado por face: a versão leve não traz as normais.
      const material = new MeshStandardMaterial({
        color: COR_DO_FOSSIL,
        roughness: 0.85,
        flatShading: true,
        side: DoubleSide,
      });
      cena.add(new Mesh(geometria, material));
      enquadrar();
      habilitar(true);
      avisar('');
    },
    undefined,
    () => avisar('Não foi possível abrir o modelo. Recarregue a página ou baixe o arquivo.'),
  );
}

const raiz = document.getElementById('visualizador');
if (raiz) mostrar(raiz);
