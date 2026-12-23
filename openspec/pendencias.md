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
- Tirar a faixa "O portal está em construção."
- Apagar os dados fictícios, se foram carregados.
- Páginas próprias para erro do servidor (500), arquivo grande demais (413) e pedidos demais (429). Hoje aparece a página crua do Django ou do Nginx.
- Guardar no repositório, ou em outro lugar seguro, o original da pegada. Só os derivados estão aqui.

## Dinotour

- Nomes de sítios sem acento no original, para uma pessoa conferir.
- Fotos importadas a rever antes de o portal ir ao ar. A da Passagem das Pedras traz o nome de um autor no arquivo e pode precisar de autorização. Por decisão do usuário, não há crédito de foto por enquanto.
- O código de partida não tem licença: falta confirmar a permissão de uso com quem o escreveu.
- São 26 sítios no Dinotour original e 32 no plano. Faltam 6.
- Banda do servidor. Com 8K a 80 Mbps (taxa suposta), 20 pessoas ao mesmo tempo pedem cerca de 1,6 Gbps.
- O que fazer com o Dinotour antigo depois da troca.
- Vídeos em óculos de realidade virtual (issue #33). A foto 360 nos óculos ainda não foi testada em um aparelho de verdade.

## Sugestões sem resposta

- Escolher a ordem das mídias e uma capa por sítio do Dinotour. Por enquanto valem a ordem de envio e a primeira foto.
- Desligar o Dinotour antigo e redirecionar o endereço quando o portal entrar no ar.
- Recuperar a senha por e-mail e sair sozinho por inatividade.
- Quem recusa um envio escreve o motivo, e o autor vê.
- Registrar no log as entradas e as tentativas recusadas.
- Fotos na lista de modelos 3D.
