# Design

## Context

`carregar_exemplos` e `apagar_exemplos` valem para todas as áreas. O requisito dos dez artesãos está em `catalogo-artesaos`.

## Decisions

### Onde fica

App `exemplos`, sem modelos nem migração, com os dois comandos e um módulo por assunto. Nada fora do app importa dele. Os nomes e textos exatos são dados do código, em `exemplos/`, e podem mudar sem mudar esta especificação.

### O que é criado

Tudo publicado, com "Exemplo" no nome e slug fixo começando por `exemplo--`, com dois hífens. O portal nunca gera dois hífens a partir de um nome, então nenhum cadastro feito no painel tem um slug desses. A gravação é direta nos modelos, sem envio, aprovador nem log, que registra ações de pessoas.

| Área | O quê |
| --- | --- |
| Artesãos | dez, dois por categoria |
| Equipe do catálogo | cinco pessoas, com a figura sem rosto nas cinco cores, só se não houver ninguém na equipe. Os realizadores são instituições de verdade e vêm de `carregar_realizadores` |
| Guias | `exemplo-guia-01` e `-02`, sem senha utilizável, com perfil publicado (foto desenhada, telefone e rede) |
| Dinotour | 4 sítios: um com foto 360 e duas fotos, um com duas fotos, um sem mídia e um com foto e coordenadas ocultas. Nenhum vídeo |
| Locais | 6, dois de cada tipo. Um dos sítios aponta para o sítio com foto 360 do Dinotour |
| Roteiros | 2, um de cada guia, com 3 e 4 pontos; os dois guias fazem o primeiro |
| Ações | por área de `acoes.areas.secoes()`: 2 publicadas, com 2 fotos prontas cada, e 1 rascunho sem foto |
| Infográfico | 4 números, só se não houver nenhum; o rótulo termina em `(exemplo)` |
| Modelos 3D | 3: ovo, pegada de três dedos e amonite, em STL gerado, autor `Portal (exemplo)`, licença CC0 |
| Aprovação | 1 perfil pendente da conta `teste-artesao` e 1 roteiro pendente da conta `teste-guia` |

- **Imagens:** desenhadas pelo comando, com a palavra "EXEMPLO" e sem rosto, e gravadas pelo mesmo caminho das enviadas (`imagens.processar`, `processar_360`, `modelos3d.conversao.gerar_leve`). A foto 360 é um JPEG de 2000 × 1000 com a metadata GPano. As fotos das ações não passam pela detecção de rostos, porque não há rosto, e ficam sem `confirmada_por`.
- **Tamanho das imagens desenhadas:** paisagem 1600 × 1200, retrato 1200 × 1500 e produto 1200 × 1000.
- **Contatos:** telefones `(83) 90000-` e endereços `example.com`, como nos artesãos.
- **Coordenadas:** números redondos, em uma grade inventada perto de Sousa (`-6.70` a `-6.80`, `-38.10` a `-38.40`). Não são de nenhum sítio.
- **Descrição:** toda descrição, relato e apresentação diz que o conteúdo é inventado para teste.

### Contas de teste

| Conta | Papel |
| --- | --- |
| `teste-administrador` | administrador do portal |
| `teste-admin-<slug>`, uma por seção | administrador da seção |
| `teste-artesao` | artesão, com perfil e um portfólio vazio na categoria Têxtil, a primeira da lista do código |
| `teste-guia` | guia, com perfil |
| `teste-modelos-3d` | cuida da biblioteca 3D |
| `teste-infografico` | edita os números do infográfico |

- **Senha:** uma só para todas, sorteada a cada execução com `secrets.token_urlsafe(12)`, gravada só como hash e escrita na saída, no fim, depois que a transação termina. Rodar de novo sorteia outra e encerra as sessões abertas. Não pede troca na primeira entrada.
- **Reconhecer a conta:** nome exato **e** e-mail `<nome>@exemplos.invalid`, que nenhuma tela do portal grava. Conta com o nome e outro e-mail é de alguém: aviso, e nada muda.
- **Conta de exemplo** (`exemplo-catalogo-…` e `exemplo-guia-…`): nome exato e e-mail `<nome>@example.com`, ou, para as criadas antes desta mudança, sem senha utilizável. Se um administrador lhe der uma senha pelo painel, ela continua sendo de exemplo e é apagada.
- `teste-artesao` e `teste-guia` não aparecem no site enquanto os envios deles não forem aprovados.

### Rodar de novo

- O que existe, pelo slug ou nome de usuário, fica como está, mesmo editado. Só o que falta é criado, e um sítio, ação ou roteiro que já existe não recebe mídia nem ponto.
- Conta de exemplo ou de teste desativada por `apagar_exemplos` volta a valer, com papel e conteúdo. Vale também para os dez artesãos e os dois guias. Se quem a desativou foi uma pessoa, ela ainda tem papel, permissão ou senha utilizável, e fica desativada.
- Papel que falta em uma conta de teste ativa é devolvido.
- Tudo em uma transação. Se falhar, os arquivos já gravados são apagados.
- A conta de teste desativada por uma pessoa também recebe a senha nova, para a antiga não voltar a valer se alguém a reativar.
- Uma execução por vez, com trava no banco.

### Apagar

Roda sempre, com ou sem `PORTAL_EXEMPLOS`. Em uma transação, nesta ordem:

1. Envios das contas de exemplo e de teste.
2. Roteiros de exemplo, pelo slug. Roteiro criado por uma conta de teste também sai.
3. Locais de exemplo que nenhum roteiro nem envio pendente de roteiro usa. O usado fica, e a saída diz o nome e o motivo.
4. Sítios do Dinotour de exemplo, com as mídias. Fica, com aviso, o que tiver um local que não é de exemplo, ou que ficou no passo 3, ligado a ele: excluí-lo tiraria o passeio de um cadastro de verdade.
   Um sítio que só um local apagado escondia passa a ter a opção de ocultar ligada, como em `dinotour`.
5. Ações, modelos 3D, números e equipe do catálogo de exemplo. A equipe é reconhecida pelo grupo e pelo nome exato.
6. Contas. Uma conta citada no log ou em outro registro protegido (foto confirmada, envio decidido) não é apagada: perde papéis, permissões, senha e acesso.

- **Só pelos nomes e slugs da lista do código**, nunca pelo começo do nome. Um cadastro de verdade chamado "Exemplo de alguma coisa" não é tocado.
- Quem mudou um exemplo pelo painel perde a mudança: ele continua sendo exemplo.
- O que uma conta de teste cadastrou pelo painel (fora roteiros, perfil e portfólio dela) não é exemplo e fica.
- Os arquivos saem do disco depois que a transação termina, pelos sinais de cada app.
- Se uma conta de teste cadastrou alguém, ou mudou papel, permissão ou senha de alguém, a saída cita essas pessoas, para um administrador conferir. Elas ficam: podem ser de verdade.
- Um vídeo que uma conta de teste estava enviando para um sítio de verdade perde o envio pela metade.
- A saída conta o que foi apagado, por área.

### Proteção

- `carregar_exemplos` só roda com `PORTAL_EXEMPLOS=1`.
- `docs/desenvolvimento.md` tem uma seção própria, com os comandos do Docker Compose, a lista de contas e o aviso de apagar os exemplos antes de publicar o portal: desligar a variável não apaga nada.

## Risks / Trade-offs

- Há uma conta de administrador do portal com senha conhecida por quem rodou o comando. A senha é forte e sorteada, mas o portal que vai ao ar precisa rodar `apagar_exemplos` antes.
- A senha aparece na saída do comando e pode ficar no histórico do terminal.
