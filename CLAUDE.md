# Portal paleontológico: regras comuns

Estas regras valem para o portal novo, em Django. O site em Astro que está neste repositório serve de referência de layout e não recebe funcionalidade nova.

## Branches

- `portal-django` é a base de todo o trabalho novo. Cada issue tem o seu branch, criado a partir dela, e o PR volta para ela.
- Não envie nada direto para a `master`.

## Stack

Django com templates no servidor, PostgreSQL, Tailwind com daisyUI, HTMX e o mínimo de JavaScript. Docker Compose com três contêineres: banco, Django e Nginx. Sem React, Vue ou conversão de vídeo no servidor.

## Especificação

- O que fazer está em `openspec/`. Leia o `proposal.md` e o `spec.md` da mudança antes de começar.
- Cada requisito tem uma linha `Origem:`. "ligação" quer dizer que falta confirmar: não comece o código antes disso.
- O que está em "Pendente" ou "Sugestões sem resposta" não é requisito. Não implemente e não escolha sozinho: pergunte na issue.
- Uma funcionalidade só está pronta quando todo cenário tem teste e todos os testes passam.

## Fluxo de uma issue

1. O agente `testes` cria o branch da issue e escreve os testes a partir dos cenários. Os testes falham, porque o código não existe. Ele anota na issue o commit dos testes.
2. O agente `codigo` continua no mesmo branch e implementa até os testes passarem. Não altera testes.
3. Se `codigo` achar um teste errado, abre uma issue de contestação e para. Ela bloqueia a issue de código.
4. O agente `lider-de-teste` julga. Se o teste estiver errado, `testes` corrige e anota o commit novo. Se a dúvida mudar um requisito, quem decide é uma pessoa.
5. O PR é aberto e o agente `revisor-seguranca` revisa.
6. Uma pessoa faz o merge. Nenhum agente faz merge.

No máximo dois ou três agentes ao mesmo tempo.

## Testes

- Todos os testes ficam em `tests/`, na raiz, com pytest. Nenhum teste dentro dos apps.
- Cada teste cita no nome ou na docstring o requisito e o cenário que cobre.
- Nunca pule, apague ou afrouxe um teste para a suíte passar.

## Segurança

- Nenhuma senha, chave ou banco de dados no repositório, nem como exemplo. Configuração vem de variável de ambiente.
- Não existe senha padrão de administrador.
- Toda permissão é conferida no servidor. Esconder o botão não basta.
- Excluir ou alterar nunca acontece por GET.
- Toda ação que cria, altera, exclui, publica, aprova ou recusa algo pelo painel grava no log quem fez o quê.
- Dados pessoais e fotos reais não entram em testes nem em issues.
- O repositório é público: falha de segurança que já está no ar não vai para issue nem comentário. Avise uma pessoa em particular.
