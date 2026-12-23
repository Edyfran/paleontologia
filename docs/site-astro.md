# Site em Astro (protótipo)

> Estas instruções valem só para o protótipo em Astro, que serve de referência de layout e não recebe funcionalidade nova. **O portal é outro programa**, em Django: comece pelo [README](../README.md). As regras de conteúdo daqui (coordenadas, por exemplo) também são só do protótipo.
>
> Rode os comandos na raiz do repositório.

Protótipo do site do projeto **Pesquisa e Preservação do Patrimônio Geopaleontológico e Arqueológico da Bacia do Rio do Peixe, Paraíba**, financiado pela SECTIES-PB, com equipes da UFPB, do IF Sertão PB e da UFCG.

Este guia é para quem vai cuidar do site no dia a dia, **mesmo sem experiência com programação**. Siga os passos na ordem. Na dúvida, não publique: pergunte à coordenação.

> O planejamento completo do site está em [planejamento-site.md](planejamento-site.md).

---

## Sumário

1. [Regras de ouro](#1-regras-de-ouro)
2. [Preparar o computador (só uma vez)](#2-preparar-o-computador-só-uma-vez)
3. [Ver o site no seu computador](#3-ver-o-site-no-seu-computador)
4. [Publicar uma nova ação (passo a passo)](#4-publicar-uma-nova-ação-passo-a-passo)
5. [Trocar ou acrescentar fotos](#5-trocar-ou-acrescentar-fotos)
6. [Editar equipe, grupos, parceiros e subprojetos](#6-editar-equipe-grupos-parceiros-e-subprojetos)
   - [Complexo Científico do Sertão (IF Sertão PB)](#6b-complexo-científico-do-sertão-if-sertão-pb)
7. [Textos provisórios entre colchetes](#7-textos-provisórios-entre-colchetes)
8. [Publicar o site na internet](#8-publicar-o-site-na-internet)
9. [Trocar cores e fontes](#9-trocar-cores-e-fontes)
10. [Problemas comuns](#10-problemas-comuns)
11. [Migração para Ghost](#11-migração-para-ghost)
12. [Mapa das pastas](#12-mapa-das-pastas)

---

## 1. Regras de ouro

1. **Só publique foto com autorização de imagem.** Rosto de criança ou adolescente sem termo assinado: não publique, ou desfoque o rosto antes.
2. **Nunca mostre onde fica um sítio de pesquisa.** Escreva só o nome do município. Nada de coordenadas, nome da fazenda, "a 3 km da estrada tal" ou mapa.
3. **Toda foto passa pelo `npm run fotos`** antes de ir para o site. O celular grava a localização dentro da foto (GPS), e o comando apaga essa informação.
4. **Toda foto tem uma descrição** (o campo `alt`): uma frase dizendo o que aparece nela, para pessoas cegas que usam leitor de tela.
5. **Toda ação vira notícia em até 7 dias.**

---

## 2. Preparar o computador (só uma vez)

1. Instale o **Node.js** (versão LTS): https://nodejs.org. Aceite tudo o que o instalador sugerir.
2. Instale o **Visual Studio Code** (o editor de texto que vamos usar): https://code.visualstudio.com.
3. Copie a pasta do site para o computador. Evite pastas sincronizadas (OneDrive, Google Drive), porque deixam tudo mais lento.
4. Abra o VS Code, clique em **Arquivo > Abrir pasta** e escolha a pasta do site.
5. Abra o terminal do VS Code: menu **Terminal > Novo terminal**. Uma janelinha aparece embaixo.
6. Digite o comando abaixo e aperte Enter. Ele baixa as peças de que o site precisa e leva alguns minutos:

   ```
   npm install
   ```

Pronto. Não precisa repetir, a não ser que troque de computador.

---

## 3. Ver o site no seu computador

No terminal do VS Code, digite:

```
npm run dev
```

Abra o navegador em **http://localhost:4321**. Agora, toda vez que você salvar um arquivo, o site se atualiza sozinho.

Para parar, clique no terminal e aperte `Ctrl + C`.

---

## 4. Publicar uma nova ação (passo a passo)

Tempo estimado: 15 minutos. Tenha em mãos: data, município, de 3 a 6 fotos **autorizadas** e um parágrafo sobre a ação.

### Passo 1: prepare as fotos

1. Na pasta `fotos-originais/`, crie uma pasta com o nome da ação, só com letras minúsculas, números e hífens. Exemplo: `2027-03-oficina-escola-sousa`.
2. Coloque as fotos originais (do celular ou da câmera) dentro dela.
3. No terminal, rode:

   ```
   npm run fotos
   ```

4. O terminal mostra uma linha para cada foto, por exemplo:

   ```
   ok  2027-03-oficina-escola-sousa\IMG_0001.jpg  ->  public/fotos/2027-03-oficina-escola-sousa/img-0001.webp  (212 KB, 1600px, q82 | tinha GPS: REMOVIDO)
   ```

   As fotos prontas estão em `public/fotos/nome-da-pasta/`. Anote os nomes: você vai usá-los no passo 2.

> **Fotos do iPhone (.HEIC):** o comando não lê esse formato. No iPhone, vá em **Ajustes > Câmera > Formatos > Mais compatível** para fotografar em JPG, ou converta as fotos antes.

### Passo 2: crie o arquivo da ação

1. Abra a pasta `src/content/acoes/`.
2. Clique com o botão direito no arquivo `_MODELO-copie-este-arquivo.md` e escolha **Copiar**. Depois clique com o botão direito na pasta e escolha **Colar**.
3. Renomeie a cópia (tecla F2). Use só minúsculas, números e hífens, terminando em `.md`, por exemplo `2027-03-oficina-escola-sousa.md`. **O nome do arquivo vira o endereço da página.**
4. Preencha os campos entre os traços `---`:

| Campo | O que escrever | Exemplo |
|---|---|---|
| `titulo` | Título curto da notícia | `"Oficina de pegadas na Escola X"` |
| `data` | Data da ação: ano-mês-dia | `2027-03-15` |
| `resumo` | Uma ou duas frases (até 240 caracteres) | `"Estudantes fizeram..."` |
| `tipo` | Um destes: `campo`, `laboratorio`, `oficina`, `palestra`, `escola`, `exposicao`, `defesa`, `material-didatico` | `oficina` |
| `subprojeto` | Um destes: `pesquisa-registros`, `museu-vale`, `educacao-patrimonial`, `empreendedorismo-cultural`, `roteiro-geossitios`, `acervo-digital` | `educacao-patrimonial` |
| `municipio` | **Só o município** | `"Sousa"` |
| `capa` | Caminho da foto principal, começando em `/fotos/` | `"/fotos/2027-03-oficina-escola-sousa/img-0001.webp"` |
| `capa_alt` | O que aparece na foto | `"Estudantes moldam pegadas em argila"` |
| `galeria` | Lista das outras fotos, cada uma com `src` e `alt` (veja o modelo) | |
| `destaque` | `true` para aparecer em destaque na página inicial; senão, `false` | `false` |

5. Abaixo do segundo `---`, escreva o texto da notícia. Para um subtítulo, comece a linha com `## `.
6. Salve com `Ctrl + S` e confira em http://localhost:4321/acoes.

**Cuidado com a formatação:** mantenha os dois-pontos, as aspas e os espaços do começo das linhas exatamente como no modelo. Se algo estiver errado, o terminal mostra uma mensagem em vermelho dizendo qual campo corrigir.

### Passo 3: publique

Siga a seção [8. Publicar o site na internet](#8-publicar-o-site-na-internet).

### Apagar as ações de exemplo

As ações marcadas com o selo **EXEMPLO** (campo `exemplo: true`) são fictícias. Antes do lançamento, apague esses arquivos em `src/content/acoes/` (todos os que começam com `2026-`).

---

## 5. Trocar ou acrescentar fotos

Sempre: **original em `fotos-originais/` → `npm run fotos` → usar o caminho `/fotos/...`**.

| O quê | Onde mudar |
|---|---|
| Capa e galeria de uma ação | Campos `capa`, `capa_alt` e `galeria` do arquivo da ação |
| Foto de um subprojeto | Campos `capa` e `capa_alt` do arquivo em `src/content/subprojetos/` |
| Foto de um membro da equipe | Campo `foto` em `src/data/equipe.json` (ex.: `"/fotos/equipe/maria.webp"`) |
| Logos | Campo `logo` em `src/data/parceiros.json`. Logos em SVG ou PNG podem ir direto para `public/logos/`, sem `npm run fotos`, desde que não sejam fotos |

Enquanto uma foto não chega, o site mostra uma ilustração provisória com a legenda entre colchetes.

**Proteção automática:** antes de publicar, o site confere todas as imagens da pasta `public/`. Se alguma ainda tiver metadados (que podem incluir GPS), a publicação é **bloqueada** e o terminal diz qual arquivo corrigir.

Se precisar converter todas as fotos de novo: `npm run fotos -- --tudo`.

---

## 6. Editar equipe, grupos, parceiros e subprojetos

Os arquivos `.json` são listas. Cada item fica entre `{ }`, e os itens são separados por vírgula. **O último item não leva vírgula depois.**

### Equipe: `src/data/equipe.json`

```json
{
  "nome": "Maria da Silva",
  "funcao": "Bolsista de iniciação científica",
  "grupo": "ufcg",
  "foto": "/fotos/equipe/maria-da-silva.webp",
  "lattes": "http://lattes.cnpq.br/0000000000000000",
  "orcid": "https://orcid.org/0000-0000-0000-0000"
}
```

O campo `grupo` aceita `ufpb`, `ifsertao` ou `ufcg`. Se não houver Lattes ou ORCID, deixe `""`.

### Grupos: `src/data/grupos.json`

Nome, vínculo, e-mail e Instagram de cada grupo. Aparecem no rodapé, na página inicial e no Contato.

### Parceiros: `src/data/parceiros.json`

Instituições do rodapé. Quando chegar a logo, preencha `logo` e `url`.

### Subprojetos: `src/content/subprojetos/*.md`

Cada arquivo é um subprojeto, com todos os campos do RF03: objetivos, período, situação, coordenação, equipe, grupo responsável, financiador, número do processo, linha de pesquisa, municípios, importância, resultados e vídeos. O texto de apresentação fica abaixo do segundo `---`.

Para vídeo do YouTube, use o endereço de incorporação: `https://www.youtube.com/embed/CODIGO`.

### Tour virtual e catálogo dos artesãos

Quando os links existirem, cole-os em `src/config.ts`, nos campos `TOUR_VIRTUAL_URL` e `CATALOGO_ARTESAOS_URL`. A página passa a mostrar o conteúdo incorporado sozinha.

---

## 6b. Complexo Científico do Sertão (IF Sertão PB)

A área **/complexo-cientifico** reúne o projeto do grupo Vale dos Dinossauros de Sousa, organizado em **eixos** de trabalho, como no cronograma de entregas. Cada pasta de `src/content/` tem um arquivo `_MODELO-copie-este-arquivo.md`: copie, renomeie e preencha, como nas ações.

| O que publicar | Onde editar | Endereço no site |
|---|---|---|
| Eixo (objetivos, responsáveis, cronograma, produtos) | `src/content/eixos/*.md` | `/complexo-cientifico/nome-do-eixo` |
| Situação de um produto (Resultados da Fase 1) | Campo `situacao` dentro de `produtos`, no arquivo do eixo: `a-confirmar`, `previsto`, `em-producao` ou `entregue` | `/complexo-cientifico/resultados-fase-1` |
| Evento (pré, durante e pós-evento) | `src/content/eventos/` | `/agenda` |
| Curso FIC ou capacitação | `src/content/cursos/` | `/cursos` |
| Modelo 3D | `src/content/modelos3d/` + arquivo `.glb` em `public/modelos3d/` (ou link do Sketchfab) | `/modelos-3d` |
| Artesão do catálogo | `src/content/artesaos/` | `/catalogo-artesaos` |
| E-book, caderno ou apostila | `src/content/materiais/` + PDF em `public/materiais/` | `/materiais` |
| Vídeo 360 de um sítio | `src/data/videos-360.json` (link do YouTube) | `/tour-virtual` |
| Documentário | `src/data/documentario.json` (link do YouTube) | `/complexo-cientifico/documentario` |
| Parceiro (Secretaria, empresa, influenciador) | `src/data/parcerias.json` | `/parceiros` |
| Ação ligada a um eixo | Campo `eixo` no arquivo da ação | Página do eixo e `/acoes?eixo=...` |

Cuidados:

- **Eventos:** a página muda sozinha de "Próximo evento" para "Já aconteceu" quando o site é publicado de novo depois da data de fim. Depois do evento, acrescente as fotos no campo `fotos`.
- **Artesãos:** a foto da pessoa só aparece com `autorizacao_imagem: true` (termo assinado). WhatsApp só com números e DDD, ex.: `83999999999`.
- **Vídeos e modelos 3D** ficam no YouTube, no Sketchfab ou em `.glb` e só carregam quando o visitante clica, para a página continuar leve. Vídeo 360 do YouTube já deixa girar a cena.
- **Vídeos 360 e modelos 3D:** só o município, nunca o local exato do sítio.
- **Licença** de modelos 3D e materiais: campo `licenca` (`cc-by`, `cc-by-sa`, `cc-by-nc`, `cc-by-nc-sa`). Enquanto for `a-definir`, o site mostra o aviso entre colchetes.
- **Marca coletiva:** quando a logo oficial ficar pronta, salve em `public/logos/` e preencha `MARCA_COLETIVA_LOGO` em `src/config.ts`.
- **Datas do cronograma:** com as datas de início das fases em `INICIO_FASE_1` e `INICIO_FASE_2` (`src/config.ts`), as tabelas dos eixos trocam "Mês 3" pelo mês do calendário.
- **Pedido de oficina:** o botão "Peça uma oficina" das páginas de eixo abre o Contato já com o assunto e o tema escolhidos.

---

## 7. Textos provisórios entre colchetes

Todo texto escrito **[entre colchetes]** aparece no site destacado com tracejado vermelho. É conteúdo que um grupo ainda precisa enviar. Para resolver, apague os colchetes e escreva o texto real.

Para achar todos de uma vez: no VS Code, aperte `Ctrl + Shift + F` e procure por `[`.

Quando não sobrar nenhum, desligue a faixa amarela "Protótipo" no topo: em `src/config.ts`, mude `PROTOTIPO = true` para `PROTOTIPO = false`.

---

## 8. Publicar o site na internet

1. No terminal, rode:

   ```
   npm run build
   ```

   Esse comando confere as fotos e monta o site completo na pasta `dist/`.

2. Se aparecer **PUBLICAÇÃO BLOQUEADA**, leia a mensagem: alguma foto não passou pelo `npm run fotos`. Corrija e rode de novo.
3. Para ver a versão final antes de enviar: `npm run preview`, e abra http://localhost:4321.
4. Envie **o conteúdo da pasta `dist/`** para a hospedagem. A forma de envio depende de onde o site ficar (servidor da SECTIES ou plano B). A coordenação vai combinar isso com a TI.

### Prévia para mostrar a outras pessoas (Netlify)

Enquanto o site oficial não existe, há uma prévia em **https://paleo-rio-do-peixe.netlify.app**. Ela fica fora do Google: o campo `INDEXAR` de `src/config.ts` está em `false`.

Para atualizar a prévia depois de mudar algo, rode:

```
npm run publicar-previa
```

Na primeira vez num computador novo, entre na conta do Netlify com `npx netlify-cli login`. Os dados da prévia ficam em `.netlify/previa.json`, que não vai para o git.

> O endereço do site está em `astro.config.mjs`, no campo `site`. Ele é usado nas prévias do WhatsApp e do Instagram. Troque pelo endereço definitivo quando ele existir.

---

## 9. Trocar cores e fontes

Tudo está em **um só arquivo**: `src/styles/tema.css`. Se a SECTIES exigir um padrão visual, troque ali as cores da "Paleta base". Para ver o resultado, abra http://localhost:4321/guia-de-estilo (essa página não aparece no menu nem no Google).

Depois de mudar as cores, gere de novo a imagem de compartilhamento com `npm run og`. Confira o contraste das cores novas em https://webaim.org/resources/contrastchecker/ (o mínimo é 4,5:1 para texto).

### Trocar a imagem da pegada

A pegada que aparece no logo, nos botões, nas trilhas e nos marcadores de lista é uma só imagem: `public/icones/pegada.webp`. Para trocar:

1. Coloque a imagem nova em `fotos-originais/pegadas.png` (PNG com fundo transparente, de preferência quadrado).
2. Rode `npm run pegada`. Ele corta as bordas vazias, remove metadados e gera `public/icones/pegada.webp`, o ícone da aba (`public/favicon.png`) e o ícone do celular (`public/apple-touch-icon.png`).
3. Rode `npm run og` para atualizar a imagem de prévia.

Se a pegada nova apontar para outra direção, ajuste `PEGADA_INCLINACAO` em `src/lib/desenhos.ts` até que, nas trilhas, ela aponte para onde o passo vai.

---

## 10. Problemas comuns

| O que aparece | O que fazer |
|---|---|
| `'npm' não é reconhecido` | O Node.js não foi instalado. Volte à seção 2 e reinicie o computador. |
| Mensagem vermelha citando um campo (ex.: `tipo`) | O valor do campo não está na lista aceita. Confira a grafia, sem acento: `laboratorio`, `exposicao`. |
| `resumo: deve ter até 240 caracteres` | Encurte o resumo. |
| A foto não aparece | Confira se o caminho começa com `/fotos/` e se o nome está igual ao do arquivo em `public/fotos/` (maiúsculas contam). |
| `PUBLICAÇÃO BLOQUEADA` | Uma imagem tem metadados. Passe a original pelo `npm run fotos` e apague a versão antiga. |
| Erro em `.json` | Quase sempre é vírgula sobrando no último item ou faltando entre dois itens. |

Os desenvolvedores também têm `npm run telas`, que tira screenshots das páginas em 375, 768 e 1440 px. Precisa do Python e do Playwright para Python.

---

## 11. Migração para Ghost

A plataforma provável na SECTIES é o **Ghost**. Este protótipo organiza o conteúdo do mesmo jeito que o Ghost, para que a mudança não perca trabalho.

### Como cada parte vira Ghost

| Aqui no protótipo | No Ghost | Observações |
|---|---|---|
| Ação (`src/content/acoes/*.md`) | **Post** | Um arquivo = um post |
| `titulo` | Título do post (`title`) | |
| nome do arquivo | `slug` (endereço) | Ex.: `/acoes/2027-03-oficina-escola-sousa/` |
| `data` | Data de publicação (`published_at`) | |
| `resumo` | Resumo (`custom_excerpt`) | Ghost aceita até 300 caracteres |
| `capa` / `capa_alt` | Imagem de destaque (`feature_image` / `feature_image_alt`) | Envie a versão `.webp` já sem metadados |
| `galeria` | **Cartão de galeria** no corpo do post | Uma galeria com as mesmas fotos e descrições |
| `tipo` | **Tag pública** do tipo | Ex.: tag "Oficina" (slug `oficina`) |
| `subprojeto` | **Tag pública** do subprojeto | Ex.: tag "Educação patrimonial" (slug `educacao-patrimonial`) |
| `municipio` | Primeira linha do post + **tag interna** `#municipio-sousa` | A tag interna não aparece para o público; serve para o futuro mapa de impacto |
| `destaque: true` | Post em destaque (`featured`) | |
| `exemplo: true` | **Não migrar** | Ações fictícias do protótipo |
| Texto em Markdown | Corpo do post | Cole no editor; subtítulos `##` viram títulos |
| Subprojeto (`src/content/subprojetos/*.md`) | **Página** + **tag** com o mesmo slug | A página tem a ficha do RF03; a tag reúne as ações |
| Campos do subprojeto (período, processo etc.) | Bloco "Ficha do subprojeto" na página | O Ghost não tem campos personalizados: use um cartão HTML copiado de um modelo |
| `src/data/equipe.json` | Página "Equipe" com cartões em HTML | Modelo de cartão para copiar e colar |
| `src/data/parceiros.json` | Rodapé do tema (`partials/footer.hbs`) | Logos em `assets/` do tema |
| `src/data/grupos.json` | Página "Contato" e rodapé | |
| Formulário de Contato | Google Forms ou Tally incorporado | Com e-mail institucional recebendo as respostas |
| Tour virtual e catálogo | Cartão de incorporação (embed) ou botão com link | |
| Inglês e espanhol | Páginas traduzidas com tags internas `#en` e `#es` | Seletor de idioma no tema |
| Cores e fontes (`tema.css`) | Variáveis CSS do tema Ghost | O arquivo pode ser copiado quase igual |

### Rotas sugeridas (`routes.yaml` do Ghost)

Um exemplo para validar com a TI da SECTIES. Ele faz cada subprojeto ter endereço próprio, mostrando o conteúdo da página e, embaixo, as ações com a tag dela:

```yaml
routes:
  /subprojetos/educacao-patrimonial/:
    controller: channel
    filter: tag:educacao-patrimonial
    template: subprojeto
    data: page.educacao-patrimonial
  # repita para os outros cinco subprojetos

collections:
  /acoes/:
    permalink: /acoes/{slug}/
    template: acoes

taxonomies:
  tag: /tag/{slug}/
  author: /autor/{slug}/
```

### Ordem recomendada da migração

1. Criar as **tags**: os 8 tipos e os 6 subprojetos, com os mesmos slugs deste protótipo.
2. Criar as **páginas**: Sobre, os 6 subprojetos, Equipe, Visite o Vale, Catálogo, Contato.
3. Criar os **posts** das ações, do mais antigo para o mais novo, enviando as fotos `.webp` de `public/fotos/`.
4. Adaptar o tema: cores de `tema.css`, rodapé com logos e templates `subprojeto.hbs` e `acoes.hbs`.
5. Conferir a prévia de alguns links no WhatsApp antes de divulgar.

Com muitas ações, dá para automatizar os passos 3 e 4 pela Admin API do Ghost. Os arquivos `.md` já têm todos os campos necessários.

---

## 12. Mapa das pastas

```
docs/                    planejamento do site
fotos-originais/         fotos originais (não vão para o site nem para o git)
public/fotos/            fotos prontas (geradas pelo npm run fotos)
public/og/               imagem de prévia para WhatsApp/Instagram
scripts/                 comandos: fotos, verificação, imagem de prévia, screenshots
src/content/acoes/       uma ação por arquivo (+ modelo para copiar)
src/content/subprojetos/ um subprojeto por arquivo
src/content/eixos/       eixos do Complexo Científico (cronograma de entregas)
src/content/eventos/     agenda (também cursos/, modelos3d/, artesaos/, materiais/)
src/data/                equipe, grupos, parceiros, vídeos 360, documentário, parcerias, itens "em breve"
src/config.ts            faixa de protótipo, links do tour e do catálogo
src/styles/tema.css      cores, fontes e espaçamentos
src/pages/               páginas do site (uma por endereço)
src/components/          peças reutilizáveis (cartões, menu, rodapé...)
```

### Comandos

| Comando | Para quê |
|---|---|
| `npm install` | Preparar o projeto (uma vez) |
| `npm run dev` | Ver o site enquanto edita |
| `npm run fotos` | Converter fotos e remover GPS/metadados |
| `npm run verificar-fotos` | Conferir se alguma imagem de `public/` tem metadados |
| `npm run build` | Montar o site para publicar (pasta `dist/`) |
| `npm run preview` | Ver a versão montada |
| `npm run publicar-previa` | Atualizar a prévia no Netlify |
| `npm run og` | Gerar de novo a imagem de prévia |
| `npm run pegada` | Gerar a pegada e os ícones a partir de `fotos-originais/pegadas.png` |
| `npm run telas` | Screenshots em 375, 768 e 1440 px (desenvolvimento) |
