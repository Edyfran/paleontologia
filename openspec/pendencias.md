# Pendências das partes prontas

O que ficou em aberto nas capacidades de `openspec/specs/`. **Nada aqui é requisito**: não implemente sem a resposta de uma pessoa. As mudanças em andamento têm as pendências no próprio `proposal.md`.

## Código e especificação não batem

Achados em 2026-12-23, na comparação do código com a especificação. Falta decidir qual dos dois muda.

| Onde | A especificação diz | O código faz |
| --- | --- | --- |
| `registro-atividades`, "Alteração fora das aprovações" | o log mostra **qual** número do infográfico mudou | grava só "Números do infográfico" |
| `acoes`, "Detecção de rostos" | a tela de borrar abre se achar um rosto | abre sempre, por causa da confirmação em cada foto; o texto do requisito é que ficou para trás |
| `base-portal` | HTMX faz parte do portal | toda página carrega o arquivo, e nenhuma tela o usa |
| `login-permissoes`, "Entrada no painel" | a pessoa vê as partes que o papel permite | o menu está certo, mas a tela inicial do painel não tem botão para Dinotour, Registros nem Equipe e realizadores |

## Feito sem confirmação por escrito

A origem destes requisitos é "ligação", e a regra do projeto pede confirmação antes do código. O código já existe:

- `turismo`: cadastro de locais, roteiros, lista de guias e roteiro livre para qualquer guia.

## Falta antes de ir ao ar

- Domínio, HTTPS e publicação no servidor.
- Agendar `apagar_arquivos_sobrando` e `apagar_registros_antigos`.
- Tirar a faixa "Portal em construção: textos e imagens ainda podem mudar."
- Apagar os dados fictícios, se foram carregados.
- Páginas próprias para erro do servidor (500), arquivo grande demais (413) e pedidos demais (429). Hoje aparece a página crua do Django ou do Nginx.
- Guardar no repositório, ou em outro lugar seguro, o original da pegada. Só os derivados estão aqui.

## Sugestões sem resposta

- Recuperar a senha por e-mail e sair sozinho por inatividade.
- Quem recusa um envio escreve o motivo, e o autor vê.
- Registrar no log as entradas e as tentativas recusadas.
- Fotos na lista de modelos 3D.
- Quais páginas do site em Astro refazer: sobre, subprojetos, equipe, parceiros, agenda, cursos e contato.
- Traduzir o portal. `/en/` e `/es/` só dizem que a versão ainda não está pronta.
- Nome do instituto federal: os textos dizem "IF Sertão PB", e a logo do rodapé, "Instituto Federal da Paraíba, Campus Sousa".
