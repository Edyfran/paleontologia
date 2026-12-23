# Design

## Context

Todas as áreas usam estas regras. O que é de cada área está na capacidade dela.

## Decisions

- **Administrador do portal** é `is_superuser`. O primeiro nasce pelo comando `createsuperuser`. O admin do Django não é registrado.
- **`contas.Secao`** (`slug`, `nome`), criada por migração com: `artesaos`, `turismo`, `dinotour`, `reflorestamento`, `educacao` e `biblioteca-3d`.
- **`contas.Vinculo`** (`usuario`, `papel`, `secao`), único por conjunto. `papel` é `administrador`, `artesao` ou `guia`. Artesão só existe na seção `artesaos`, e guia só na `turismo`. A mesma pessoa pode ter vários vínculos.
  Nomes das seções no painel e no site: Artesãos, Turismo, Dinotour, Reflorestamento, Educação e Biblioteca 3D.
- **`contas.Usuario`** tem também `deve_trocar_senha` e `versao_sessao`, um número que entra no cálculo da sessão: subir esse número encerra as sessões abertas. O nome de usuário não se repete, nem mudando maiúsculas.
- **Permissões avulsas** em `Usuario`: `pode_modelos_3d` e `pode_infografico`. Só o administrador do portal concede.
- **`contas/permissoes.py`** concentra as regras, e toda tela usa estas funções. Todas recebem um usuário e negam a quem está inativo ou não entrou:
  - `administra_portal(usuario)`
  - `administra_secao(usuario, slug)`: administrador do portal ou da seção
  - `pode_aprovar(usuario, slug)` e `pode_publicar(usuario, slug)`: quem administra a seção
  - `pode_cadastrar(usuario, papel, slug)`: `artesao` e `guia` por quem administra a seção; `administrador` só pelo administrador do portal
  - `pode_editar_infografico(usuario)`: administrador do portal ou `pode_infografico`
  - `pode_cadastrar_local(usuario)`: quem administra `turismo`
  - `pode_administrar_dinotour(usuario)`: quem administra `dinotour`
  - `vinculo_de_guia(usuario)`: o vínculo de guia, ou nada
  - `pode_redefinir_senha(autor, pessoa)`: em `recuperacao-acesso`
  - `pode_cadastrar_modelo(usuario)`: administrador do portal, da seção `biblioteca-3d` ou `pode_modelos_3d`
- **Cadastro de pessoas:** quem cadastra define uma senha provisória, e a pessoa é obrigada a trocá-la na primeira entrada (`deve_trocar_senha`). A senha nova precisa ser diferente da provisória. Sem isso, quem cadastra saberia a senha, e o log não provaria quem fez o quê. Para dar outro papel a quem já existe, basta o nome de usuário: a senha e os dados não mudam.
- **`contas.Perfil`**: um por vínculo de artesão ou guia. Só guarda o que foi aprovado. A tabela diz quem usa cada campo.

| Campo | Limite | Quem |
| --- | --- | --- |
| `nome_publico` | 120, obrigatório | os dois |
| `apresentacao` | 2.000 | os dois |
| `telefone` | 20 | os dois |
| `redes` | lista de endereços | os dois |
| `endereco` | 200 | artesão |
| `publicar_endereco` | sim ou não, desligado por padrão | artesão |
| `email_publico` | 254 | artesão |
| `whatsapp` | 20 | artesão |
| `cidade` | 80 | artesão |
| `foto` | uma imagem, regras em `turismo` | guia |

  Como cada contato é conferido e aparece no site está em `catalogo-artesaos` e, para o guia, em `turismo`.
- **App `aprovacao`, modelo `Envio`** (`autor`, `secao`, `alvo` genérico, `dados` em JSON, `situacao`, `criado_em`, `decidido_por`, `decidido_em`). `situacao` é `pendente`, `aprovado` ou `recusado`. O conteúdo proposto fica no envio e só vai para o alvo na aprovação, por isso a versão aprovada continua no ar. Um envio novo do mesmo autor para o mesmo alvo substitui o pendente. Um envio decidido não muda mais.
- **`aprovacao/servicos.py`**: `enviar(autor, alvo, secao, dados)`, `aprovar(envio, quem)` e `recusar(envio, quem)`. As duas últimas lançam `PermissionDenied` para quem não pode aprovar e travam o registro durante a decisão. Cada modelo que aceita envio declara `CAMPOS_ENVIO`, e outro campo é recusado.
- **Senha provisória não acumula poder:** enquanto a pessoa não trocar a senha, uma conta que já existe não recebe papel de administrador nem permissão avulsa. Sem isso, quem cadastrou e ainda sabe a senha ganharia esse poder. A lista de pessoas mostra quem ainda não trocou.
- **Desativação:** `contas.servicos.salvar_permissoes(autor, pessoa, **campos)` trava os administradores do portal, confere de novo o autor no banco e lança `PermissionDenied` se ele não puder mais. Desativar encerra as sessões, e reativar não as traz de volta.
- **Alvo apagado:** `enviar` lança `aprovacao.servicos.AlvoInexistente` e não cria envio.
- **Papel removido:** o envio pendente daquele vínculo passa a `recusado`, com `decidido_por` igual a quem removeu.
- **Pontos de extensão:** o modelo que recebe envio pode declarar `conferir_envio`, `limpar_apos_envio`, `nome_no_log`, `titulo_na_fila` e `mostrar_na_fila`. É assim que perfil, portfólio e roteiro usam a mesma fila.
- **Log:** as ações desta parte estão na tabela de `registro-atividades`.
- **Sessão e envio de arquivo:** dois passos próprios rodam antes das telas. `contas.acesso.EnvioSoComLogin` manda para a entrada quem faz um POST em `/painel/` sem ter entrado, sem ler o corpo. `contas.acesso.TrocaDeSenhaObrigatoria` leva quem tem senha provisória para `/painel/senha/`. As telas do painel saem sem cache.
- **Senha:** as quatro regras do Django (não parecer com os dados da pessoa, ter 8 caracteres, não ser comum e não ser só números). A ajuda na tela diz: "Pelo menos 8 caracteres, não só números. A pessoa é obrigada a trocar assim que entrar."
- **Quem não pode aprovar não aprova nem o próprio envio.** Quem administra a seção pode aprovar inclusive o próprio.
- **Endereços:**

| Endereço | Uso | Quem |
| --- | --- | --- |
| `/entrar/` | login (`username`, `password`) | todos |
| `/sair/` | saída, só por POST | quem entrou |
| `/painel/` | início, só com os atalhos permitidos | quem entrou |
| `/painel/senha/` | troca da própria senha (`old_password`, `new_password1`, `new_password2`) | quem entrou |
| `/painel/pessoas/` | lista: o administrador do portal vê todos, o da seção vê os da seção dele | quem administra |
| `/painel/pessoas/nova/` | cadastro (`username`, `first_name`, `last_name`, `senha`, `papel`, `secao`) | `pode_cadastrar` |
| `/painel/pessoas/papel/` | outro papel para quem já existe (`username`, `papel`, `secao`) | `pode_cadastrar` |
| `/painel/pessoas/<id>/permissoes/` | `pode_modelos_3d`, `pode_infografico` e `is_active` | administrador do portal |
| `/painel/pessoas/<id>/senha/` | senha provisória nova, em `recuperacao-acesso` | `pode_redefinir_senha` |
| `/painel/vinculos/<id>/remover/` | tira o papel, só por POST | `pode_cadastrar` |
| `/painel/perfil/<id do vínculo>/` | edição do próprio perfil (os campos do perfil) | dono do vínculo |
| `/painel/aprovacoes/` | envios pendentes das seções que a pessoa administra | quem administra |
| `/painel/aprovacoes/<id>/aprovar/` e `/recusar/` | decisão, só por POST | `pode_aprovar` |

- **Respostas:** sem login, o painel redireciona para `/entrar/?next=...`. Com login e sem permissão, responde 403. Formulário inválido volta com código 200 e as mensagens. O campo `secao` recebe o slug.

## Layout das telas

O molde do painel e dos formulários está em `padrao-visual`.

- **Entrar:** coluna estreita no centro, sem o cabeçalho do site. "Entrar no painel", nome de usuário, senha, botão "Entrar", "Esqueceu a senha? Fale com quem fez o seu cadastro." e "Voltar ao site". Senha errada, conta que não existe e conta desativada dão a mesma mensagem: "Usuário ou senha incorretos. Confira e tente de novo."
- **Início do painel:** "Olá, <nome>" e uma grade de botões, um por atalho permitido. Os de quem administra vêm primeiro: "Aprovações (N esperando)", "Pessoas cadastradas", "Cadastrar pessoa" e "Dar outro papel". Depois vêm os outros itens do menu. "Cadastrar pessoa" e "Dar outro papel" são os únicos que o menu não tem.
- **Pessoas:** em cima, "Cadastrar pessoa" e "Dar outro papel". Um cartão por pessoa, em ordem de nome, com o nome de usuário, os avisos "Conta desativada" e "Ainda não trocou a senha", os papéis e os botões "Permissões" e "Redefinir senha", se permitidos. "Tirar papel" abre a confirmação ali mesmo e avisa que o que espera aprovação será recusado.
- **Cadastrar pessoa:** nome, sobrenome, nome de usuário, senha provisória, papel e seção. Papel e seção só oferecem o que quem cadastra pode dar.
- **Trocar senha:** senha atual, nova e repetida. Com senha provisória, a tela avisa e o menu some.
- **Meu perfil:** um cartão com o que está aprovado, outro, com borda de aviso, com o que espera aprovação, cada um com a sua foto, no caso do guia, e o formulário, com o aviso de que tudo o que for preenchido fica público depois de aprovado, menos o endereço sem a opção marcada.
- **Aprovações:** um cartão por envio, do mais antigo para o mais novo, com autor, seção e data. Cada campo aparece em dois quadros, "Agora" e "Proposto". O que mudou tem borda. O que não mudou diz "(sem mudança)". Embaixo, "Aprovar" e "Recusar". Se o cadastro foi apagado, só dá para recusar.
- **Acesso negado (403):** coluna no centro, sem o cabeçalho do site, com "Voltar ao painel".

## Risks / Trade-offs

- O administrador do portal não pode desativar a si mesmo, para o portal não ficar sem ninguém.
- A lista de pessoas não tem páginas nem busca. Com centenas de pessoas, vai precisar.
