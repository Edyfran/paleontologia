# Pendências das partes prontas

O que ficou em aberto nas capacidades de `openspec/specs/`. **Nada aqui é requisito**: não implemente sem a resposta de uma pessoa. As mudanças em andamento têm as pendências no próprio `proposal.md`.

## Código e especificação não batem

Achados em 2026-12-23, na comparação do código com a especificação. Falta decidir qual dos dois muda.

| Onde | A especificação diz | O código faz |
| --- | --- | --- |
| `base-portal` | HTMX faz parte do portal | toda página carrega o arquivo, e nenhuma tela o usa |

## Feito sem confirmação por escrito

A origem destes requisitos é "ligação", e a regra do projeto pede confirmação antes do código. O código já existe:

- `turismo`: cadastro de locais, roteiros, lista de guias e roteiro livre para qualquer guia.

## Falta antes de ir ao ar

- Domínio, HTTPS e publicação no servidor.
- Agendar `apagar_arquivos_sobrando` e `apagar_registros_antigos`.
- Tirar a faixa "O portal está em construção."
- Apagar os dados fictícios, se foram carregados.
- Páginas próprias para erro do servidor (500), arquivo grande demais (413) e pedidos demais (429). Hoje aparece a página crua do Django ou do Nginx.
- Guardar no repositório, ou em outro lugar seguro, o original da pegada. Só os derivados estão aqui.

## Sugestões sem resposta

- Recuperar a senha por e-mail e sair sozinho por inatividade.
- Quem recusa um envio escreve o motivo, e o autor vê.
- Registrar no log as entradas e as tentativas recusadas.
- Fotos na lista de modelos 3D.
