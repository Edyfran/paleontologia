# Design

## Context

O portal não envia e-mail. A tela de entrada manda quem esqueceu a senha falar com quem fez o cadastro, que pode ser um administrador de seção.

## Decisions

### Redefinir a senha

- **`contas.permissoes.pode_redefinir_senha(autor, pessoa)`:**
  - ninguém redefine a própria por aqui, porque para isso existe `/painel/senha/`;
  - o administrador do portal redefine a de qualquer outra pessoa;
  - o administrador de seção redefine só se a pessoa tem ao menos um papel, todos os papéis dela são de artesão ou guia nas seções que ele administra, e ela não administra o portal nem tem permissão avulsa. Sem isso, ele entraria na conta dela e ganharia um poder que não tem.
- **`contas.servicos.redefinir_senha(autor, pessoa, senha)`:** trava a pessoa, confere de novo a permissão no banco e lança `PermissionDenied` se ela não valer mais. Grava a senha, liga `deve_trocar_senha`, encerra as sessões, apaga as tentativas erradas da conta e grava no log `alterou`, item com o nome de usuário, `detalhe` "senha redefinida", sem seção. Tudo na mesma transação. A senha não aparece no log nem em relatório de erro.
- **Papel e permissão contra senha provisória:** `dar_papel` e `salvar_permissoes` também travam a pessoa e conferem no banco a regra "senha provisória não acumula poder". Só o cadastro cria um administrador já com senha provisória. Se a regra falhar no serviço, a tela volta com o erro no formulário, sem gravar nada.
- **Tela `/painel/pessoas/<id>/senha/`:** campo `senha`, com as mesmas regras e a mesma ajuda da senha provisória do cadastro. Sem permissão, 403. Depois de gravar, volta para a lista com a mensagem de entregar a senha somente à própria pessoa. Não se confere se a senha é igual à atual, porque a resposta revelaria a senha da pessoa.
- **Mensagem depois de gravar:** "Senha de <usuário> redefinida. Entregue a senha provisória somente à própria pessoa."
- **Lista de pessoas:** o botão "Redefinir senha" aparece só para quem pode, sem uma consulta por linha.
- **Troca em andamento:** se a pessoa estava trocando a própria senha quando ela foi redefinida, vale a redefinição, e a troca responde 403.
- **Conta desativada** pode ter a senha redefinida, mas continua desativada.

### Bloqueio

- **Modelo `contas.TentativaErrada`** (`conta`, `endereco`, `quando`). `conta` é um HMAC do nome de usuário em minúsculas, e não o nome, porque às vezes a pessoa digita a senha no campo errado. As linhas com mais de 15 minutos são apagadas a cada tentativa nova.
- **Limites, em 15 minutos:** 5 erros por conta e endereço; 30 erros por conta, somando todos os endereços. O segundo existe para quem troca de endereço, e é alto para um estranho não trancar o dono da conta com facilidade. Os números são escolha de projeto.
- **Reserva:** a tentativa é gravada antes de conferir a senha, com uma trava por conta (`pg_advisory_xact_lock`), e apagada se a senha estiver certa. Assim, muitos pedidos ao mesmo tempo não passam do limite.
- **Entrada certa** apaga os erros daquela conta naquele endereço. Os de outros endereços ficam.
- **Durante o bloqueio** a senha nem é conferida, e a tentativa não conta, para o bloqueio terminar mesmo que alguém insista. Conta desativada com a senha certa conta como erro.
- **Mensagem:** "Muitas tentativas. Espere 15 minutos e tente de novo, ou fale com quem fez o seu cadastro.", no formulário, com código 200. É igual para conta que existe e que não existe.
- **Endereço:** o cabeçalho `X-Real-IP`, que o Nginx do portal sempre regrava, ou `REMOTE_ADDR` se ele faltar. Valor que não é um endereço válido cai no `REMOTE_ADDR`. IPv6 conta por rede /64, porque uma só conexão tem endereços à vontade. O contêiner `web` não tem porta publicada, e por isso ninguém envia o cabeçalho direto.
- **Formulário incompleto** (sem nome ou sem senha) não conta.

## Risks / Trade-offs

- O administrador de seção pode dar o papel de artesão ou guia a uma conta sem nenhum papel e, depois, redefinir a senha dela. Ele não ganha poder com isso, e as duas ações ficam no log.
- Não há limite por endereço somando contas diferentes.
- Pessoas na mesma rede que errarem a senha da mesma conta somam os erros.
- Se um proxy de HTTPS entrar na frente do Nginx, todos chegam com o endereço dele, e o limite de 5 passa a valer para a conta inteira. O Nginx precisa ser configurado para ler o endereço original nessa mudança.
- Um atacante com 6 endereços ainda consegue trancar uma conta por 15 minutos. Redefinir a senha destranca.
