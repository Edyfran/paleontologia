// O mapa dos sítios, com o marcador por situação e o cartão. Adaptado de
// static/js/map.js de https://github.com/IntegraMaker/dinotour, commit 924e4b9,
// que não tem arquivo de licença.
//
// Nada do cadastro vira HTML: os textos entram por textContent.
import L from 'leaflet';

const [AZUL, VERMELHO] = ['#235789', '#b3261e'];
const GOTA = 'M15 1C7.3 1 1 7.2 1 14.9 1 25.5 15 41 15 41s14-15.5 14-26.1C29 7.2 22.7 1 15 1z';

// Desenho e não só cor: com mídia 360, um círculo; sem, um traço.
function icone(tem360) {
  const dentro = tem360
    ? '<circle cx="15" cy="15" r="5.5" fill="#faf6ee"/>'
    : '<path stroke="#faf6ee" stroke-width="4" stroke-linecap="round" d="M9 15h12"/>';
  return L.divIcon({
    className: 'marcador',
    html: `<svg viewBox="0 0 30 42" width="30" height="42" aria-hidden="true" focusable="false"><path fill="${tem360 ? AZUL : VERMELHO}" stroke="#faf6ee" stroke-width="2" d="${GOTA}"/>${dentro}</svg>`,
    iconSize: [30, 42],
    iconAnchor: [15, 42],
    popupAnchor: [0, -36],
    tooltipAnchor: [0, -40],
  });
}

function elemento(nome, classe, texto) {
  const novo = document.createElement(nome);
  if (classe) novo.className = classe;
  if (texto) novo.textContent = texto;
  return novo;
}

function link(texto, endereco, classe) {
  const novo = elemento('a', `botao-mapa ${classe}`, texto);
  novo.href = endereco;
  return novo;
}

function cartao(sitio) {
  const raiz = elemento('div', 'cartao-mapa');
  raiz.tabIndex = -1;
  raiz.setAttribute('role', 'group');
  raiz.setAttribute('aria-label', sitio.nome);

  const foto = elemento('div', 'cartao-mapa-foto');
  const semFoto = () => foto.replaceChildren(elemento('span', '', 'Imagem indisponível'));
  if (sitio.foto) {
    const imagem = elemento('img');
    imagem.alt = `Foto de ${sitio.nome}`;
    imagem.addEventListener('error', semFoto);
    imagem.src = sitio.foto;
    foto.append(imagem);
  } else {
    semFoto();
  }

  const texto = elemento('div', 'cartao-mapa-texto');
  texto.append(elemento('h2', 'cartao-mapa-nome', sitio.nome));
  if (sitio.descricao) texto.append(elemento('p', 'cartao-mapa-descricao', sitio.descricao));
  if (sitio.video) texto.append(link('Ver vídeo 360', sitio.video, 'botao-ocre'));
  if (sitio.foto360) texto.append(link('Entrar em 360°', sitio.foto360, 'botao-ocre'));
  const linha = elemento('div', 'cartao-mapa-linha');
  const rota = link('Traçar rota', sitio.rota, 'botao-claro');
  rota.target = '_blank';
  rota.rel = 'noopener noreferrer';
  rota.append(elemento('span', 'so-leitor', ' (abre em outra aba)'));
  linha.append(rota, link('Página do sítio', sitio.pagina, 'botao-claro'));
  texto.append(linha);

  raiz.append(foto, texto);
  return raiz;
}

function iniciar(area, sitios) {
  area.closest('[data-mapa]').hidden = false;
  // A roda do mouse só aproxima depois de um clique: a página continua rolando.
  const mapa = L.map(area, { scrollWheelZoom: false, zoomControl: false });
  area.addEventListener('click', () => mapa.scrollWheelZoom.enable(), true);
  L.control.zoom({ zoomInTitle: 'Aproximar', zoomOutTitle: 'Afastar' }).addTo(mapa);
  L.tileLayer(area.dataset.url, {
    maxZoom: 17,
    attribution: area.dataset.credito,
    // Serviços de mapa costumam exigir a referência. Só a origem vai.
    referrerPolicy: 'origin',
  }).addTo(mapa);

  const pontos = sitios.map((s) => [s.latitude, s.longitude]);
  // Com um sítio só, o zoom para em 14.
  mapa.fitBounds(L.latLngBounds(pontos).pad(0.1), { maxZoom: 14 });

  let aberto = null;
  for (const sitio of sitios) {
    const tem360 = Boolean(sitio.foto360 || sitio.video);
    const rotulo = tem360 ? sitio.nome : `${sitio.nome} (sem vídeo nem foto 360)`;
    const marcador = L.marker([sitio.latitude, sitio.longitude], { icon: icone(tem360) }).addTo(mapa);
    marcador.getElement().setAttribute('aria-label', rotulo);
    marcador.bindTooltip(elemento('span', '', rotulo), { direction: 'top' });
    const largura = window.matchMedia('(max-width: 768px)').matches ? 280 : 320;
    marcador.bindPopup(() => cartao(sitio), {
      minWidth: largura,
      maxWidth: largura,
      autoPanPaddingTopLeft: [50, 12],
      autoPanPaddingBottomRight: [12, 24],
    });
    // O Leaflet já abre com Enter. O marcador se anuncia como botão: espaço também.
    marcador.getElement().addEventListener('keydown', (e) => {
      if (e.key !== ' ') return;
      e.preventDefault();
      marcador.openPopup();
    });
    marcador.on('popupopen', ({ popup }) => {
      aberto = marcador;
      marcador.closeTooltip();
      const raiz = popup.getElement();
      const dentro = raiz.querySelector('.cartao-mapa');
      dentro.style.maxHeight = `${Math.round(area.clientHeight * 0.7)}px`;
      popup.update();
      const fechar = raiz.querySelector('.leaflet-popup-close-button');
      fechar.setAttribute('aria-label', 'Fechar');
      fechar.title = 'Fechar';
      fechar.onclick = () => marcador.getElement().focus({ preventScroll: true });
      dentro.focus({ preventScroll: true });
    });
    marcador.on('popupclose', () => {
      aberto = null;
    });
  }

  // Antes do Leaflet, que só ouve o Esc com o foco no próprio mapa.
  area.addEventListener(
    'keydown',
    (e) => {
      if (e.key !== 'Escape' || !aberto) return;
      e.preventDefault();
      e.stopPropagation();
      const marcador = aberto;
      marcador.closePopup();
      marcador.getElement().focus({ preventScroll: true });
    },
    true,
  );
}

const area = document.getElementById('mapa');
const dados = document.getElementById('sitios-do-mapa');
if (area && dados) iniciar(area, JSON.parse(dados.textContent));
