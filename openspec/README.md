# Especificação do portal

Aqui está o que o portal faz e como ele é. A meta é refazer o portal inteiro, do mesmo jeito, só com estes textos e as artes do repositório.

## Onde está o quê

- **`specs/`**: o que já está pronto. Cada capacidade tem `spec.md` (o que o portal deve fazer, com cenários) e `design.md` (dados, endereços, limites, log e telas).
- **`changes/`**: o que está em andamento. Vale por cima de `specs/`.
- **`changes/archive/`**: histórico das mudanças prontas. Não atualize: a versão que vale é a de `specs/`.
- **`pendencias.md`**: o que está em aberto nas partes prontas.

## Ordem para refazer o portal

| Ordem | Capacidade | Código |
| --- | --- | --- |
| 1 | `base-portal`: contêineres, configuração, imagens, arquivos e comandos | `config/`, `docker/`, `compose.yaml`, `paginas/` |
| 2 | `padrao-visual`: cores, letras, peças, painel e artes | `src/styles/tema.css`, `frontend/`, `templates/` |
| 3 | `login-permissoes`: pessoas, papéis e aprovação | `contas/`, `aprovacao/` |
| 4 | `registro-atividades`: log | `registro/` |
| 5 | `recuperacao-acesso`: senha e bloqueio | `contas/` |
| 6 | `changes/add-visual-site`: cabeçalho, rodapé e página inicial | `templates/` |
| 7 | `changes/add-catalogo-artesaos`: artesanato e PDF | `catalogo/` |
| 8 | `modelos-3d` | `modelos3d/` |
| 9 | `changes/add-dinotour`: passeio 360 | `dinotour/` |
| 10 | `turismo`: locais, roteiros e guias | `turismo/` |
| 11 | `acoes`: ações, borrão de rostos e infográfico | `acoes/` |
| 12 | `dados-ficticios` | `exemplos/` |

## O que o texto não reproduz

- **Artes, fontes e o modelo que acha rostos:** são arquivos. A lista está em `specs/padrao-visual/design.md`.
- **Textos pequenos de ajuda e de erro:** só os que importam estão aqui. Os outros ficam no código, e um portal refeito pode ter frases diferentes.
- **Conteúdo cadastrado:** está no banco e em `media/`, e depende das cópias de segurança.

## Regras

- Toda mudança pedida, inclusive de aparência, entra aqui antes do código, no mesmo PR.
- Todo requisito tem `Origem:`. O que foi escolha nossa fica marcado como escolha, para poder mudar.
- Pendência e sugestão nunca entram em `spec.md`.

## Quando uma mudança termina

1. Rode `openspec archive <mudança>`. Ele leva os requisitos para `specs/` e guarda a mudança no histórico.
2. Confira o "Purpose" do `spec.md` criado.
3. Leve o `design.md` para `specs/<capacidade>/`, já como ficou no código. O comando não faz isso.
4. Passe o que ficou em aberto no `proposal.md` para `pendencias.md`.
5. Atualize a tabela acima e as citações ao nome antigo.
6. Rode `openspec validate --all --strict`.

Para corrigir uma parte pronta sem mudar o que ela faz, edite `specs/` direto. Para mudar o que ela faz, abra uma mudança em `changes/`.
