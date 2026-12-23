# Design

## Context

O registro vale para o painel inteiro. A tabela abaixo cobre pessoas e aprovações. As ações de cada área estão no design dela: `modelos-3d`, `turismo`, `acoes`, `add-dinotour` e `add-catalogo-artesaos`. Entradas no painel e tentativas recusadas são sugestão sem resposta e não são registradas.

## Decisions

- **App `registro`, modelo `Registro`:** `autor` (usuário, `PROTECT`), `acao`, `item` (texto, até 255), `detalhe` (texto, até 255, pode ficar vazio), `secao` (pode ser nula, `PROTECT`) e `quando` (automático). O item é gravado como texto, e não como ligação, para o registro continuar legível depois da exclusão. Texto maior que o limite é cortado, sem erro.
- **Ações** (`Registro.Acao`): `criou`, `alterou`, `excluiu`, `publicou`, `enviou`, `aprovou`, `recusou`.
- **`registro.servicos.registrar(autor, acao, item, *, secao=None, detalhe="")`** grava e devolve o registro. É chamado na mesma transação da ação: se um dos dois falhar, nenhum fica gravado.
- **Autor explícito:** `contas.servicos.cadastrar`, `dar_papel` e a troca de senha recebem quem fez a ação.
- **Nunca entram no registro** senha nem o texto do conteúdo enviado. O `detalhe` diz quais campos mudaram, e não os valores, a não ser nas permissões e na conta ativa, que são sim ou não.
- **Uma ação que não muda nada** (salvar as permissões sem mexer em nenhuma) não gera registro. Ação recusada também não.
- **O que se registra em pessoas e aprovações:**

| Ação no painel | `acao` | `item` contém | `secao` |
| --- | --- | --- | --- |
| Cadastrar pessoa | `criou` | nome de usuário e papel | a do papel |
| Dar outro papel | `criou` | nome de usuário e papel | a do papel |
| Tirar papel | `excluiu` | nome de usuário e papel | a do papel |
| Mudar permissões ou desativar | `alterou` | nome de usuário | nenhuma |
| Redefinir a senha de outra pessoa | `alterou` | nome de usuário | nenhuma |
| Trocar a própria senha | `alterou` | nome de usuário | nenhuma |
| Enviar perfil | `enviou` | nome de usuário do dono | a do envio |
| Aprovar ou recusar | `aprovou` ou `recusou` | nome de usuário do dono | a do envio |
| Envio recusado porque o papel foi tirado | `recusou` | nome de usuário do dono | a do envio |

  Cadastrar pessoa gera um registro só, e não um da pessoa e outro do papel.
- **Formato:** o papel aparece com o rótulo ("Artesão"), a pessoa com o nome de usuário e a data como `dd/mm/aaaa hh:mm`. No envio e na aprovação, o `detalhe` lista os nomes dos campos que mudam. Nas permissões, traz o valor: `modelos na biblioteca 3D: sim`, `números do infográfico: não`, `conta ativa: não`. No envio recusado porque o papel foi tirado, `o papel foi retirado`. Quando o artesão desliga a opção do endereço, que vale na hora, `endereço fora do site`. Reenviar o mesmo texto cria um envio novo e por isso gera registro.
- **Sem seção**, o registro só aparece para o administrador do portal.
- **Tela `/painel/registros/`**, só por GET (outro método responde 405): os mais novos primeiro, 50 por página (`?page=`), com data e hora de Fortaleza, pessoa, ação, item, detalhe e seção. Página fora do intervalo mostra a última. Sem login, vai para `/entrar/`. Quem não administra nada recebe 403. O link "Registros" aparece no menu só para quem pode ver.
- **Sem edição:** não há endereço para alterar ou apagar, e o modelo não é registrado em nenhum admin.
- **Guarda:** nada é apagado antes de um ano. O comando `python manage.py apagar_registros_antigos` apaga os que têm mais de 366 dias (para um ano bissexto não perder um dia) e diz quantos foram. Ele não roda sozinho: agendar é passo da instalação no servidor.

- **Números do infográfico:** o detalhe traz os rótulos dos números que mudaram, entraram ou saíram, ou `ordem` se só a ordem mudou. Se não couberem em 255 letras, cada um é encurtado, para nenhum sumir. O valor não é gravado. O rótulo é a forma de dizer qual número foi. É escolha do assistente, aberta a mudança.

## Layout da tela

"Registros" e a frase "Quem fez o quê no painel. Os mais novos aparecem primeiro." Um cartão por registro: data e hora; pessoa, com o nome de usuário entre parênteses, ação e item em negrito; o detalhe, se houver; e a seção, ou "nenhuma". Embaixo, "Mais novos", "Página X de Y" e "Mais antigos". Sem busca nem filtro.

## Risks / Trade-offs

- O log cobre o painel. O que for feito por comando no servidor (`createsuperuser`, `changepassword`) ou direto no banco não aparece.
- Quem tem acesso ao banco consegue alterar o log.
