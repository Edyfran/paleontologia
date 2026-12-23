# Design

## Context

O painel já tem login, papéis, cadastro de pessoas e aprovação de perfis. Roteiros, infográfico e sítios do Dinotour ainda não existem.

## Goals / Non-Goals

**Goals:** o registro, a tela de consulta e o registro de todas as ações que o painel já tem.

**Non-Goals:** as ações das outras áreas. Os cenários do infográfico e do Dinotour têm aqui o registro testado pelo serviço, e o teste pela tela entra na issue de cada área. Entradas no painel e tentativas recusadas são sugestão sem resposta e não são registradas.

## Decisions

- **App `registro`, modelo `Registro`:** `autor` (usuário, `PROTECT`), `acao`, `item` (texto, até 255), `detalhe` (texto, até 255, pode ficar vazio), `secao` (pode ser nula, `PROTECT`) e `quando` (automático). O item é gravado como texto, e não como ligação, para o registro continuar legível depois da exclusão. Texto maior que o limite é cortado, sem erro.
- **Ações** (`Registro.Acao`): `criou`, `alterou`, `excluiu`, `publicou`, `enviou`, `aprovou`, `recusou`.
- **`registro.servicos.registrar(autor, acao, item, *, secao=None, detalhe="")`** grava e devolve o registro. É chamado na mesma transação da ação: se um dos dois falhar, nenhum fica gravado.
- **Autor explícito:** `contas.servicos.cadastrar`, `dar_papel` e a troca de senha passam a receber quem fez a ação.
- **Nunca entram no registro** senha nem o texto do conteúdo enviado. O `detalhe` diz quais campos mudaram, e não os valores, a não ser nas permissões e na conta ativa, que são sim ou não.
- **Uma ação que não muda nada** (salvar as permissões sem mexer em nenhuma) não gera registro. Ação recusada também não.
- **O que o painel já faz e passa a registrar:**

| Ação no painel | `acao` | `item` contém | `secao` |
| --- | --- | --- | --- |
| Cadastrar pessoa | `criou` | nome de usuário e papel | a do papel |
| Dar outro papel | `criou` | nome de usuário e papel | a do papel |
| Tirar papel | `excluiu` | nome de usuário e papel | a do papel |
| Mudar permissões ou desativar | `alterou` | nome de usuário | nenhuma |
| Trocar a própria senha | `alterou` | nome de usuário | nenhuma |
| Enviar perfil | `enviou` | nome de usuário do dono | a do envio |
| Aprovar ou recusar | `aprovou` ou `recusou` | nome de usuário do dono | a do envio |
| Envio recusado porque o papel foi tirado | `recusou` | nome de usuário do dono | a do envio |

  Cadastrar pessoa gera um registro só, e não um da pessoa e outro do papel.
- **Formato:** o papel aparece com o rótulo ("Artesão"), a pessoa com o nome de usuário e a data como `dd/mm/aaaa hh:mm`. No envio e na aprovação, o `detalhe` lista os nomes dos campos que mudam. Reenviar o mesmo texto cria um envio novo e por isso gera registro.
- **Sem seção**, o registro só aparece para o administrador do portal.
- **Tela `/painel/registros/`**, só por GET (outro método responde 405): os mais novos primeiro, 50 por página (`?page=`), com data e hora de Fortaleza, pessoa, ação, item, detalhe e seção. Página fora do intervalo mostra a última. Sem login, vai para `/entrar/`. Quem não administra nada recebe 403. O link "Registros" aparece no menu só para quem pode ver.
- **Sem edição:** não há endereço para alterar ou apagar, e o modelo não é registrado em nenhum admin.
- **Guarda:** nada é apagado antes de um ano. O comando `python manage.py apagar_registros_antigos` apaga os que têm mais de 366 dias (para um ano bissexto não perder um dia) e diz quantos foram. Ele não roda sozinho: agendar é passo da instalação no servidor.

## Risks / Trade-offs

- O log cobre o painel. O que for feito por comando no servidor (`createsuperuser`, `changepassword`) ou direto no banco não aparece.
- Quem tem acesso ao banco consegue alterar o log.
