# Design

## Context

A base em Django existe, com `contas.Usuario`. Portfólios, roteiros, ações, infográfico, sítios e modelos 3D ainda não existem.

## Goals / Non-Goals

**Goals:** entrada no painel, papéis, cadastro de pessoas, regras de permissão e fila de aprovação, com um primeiro uso real: o perfil do artesão e do guia.

**Non-Goals:** o conteúdo das outras áreas. Os cenários que dependem dele têm a regra de permissão testada aqui e o teste pela tela na issue de cada área:

| Cenário | Testado pela tela em |
| --- | --- |
| Portfólio do artesão | catálogo de artesãos |
| Roteiro do guia | turismo |
| Ações e números do infográfico | ações |
| Administração do Dinotour | Dinotour |
| Cadastro de modelo | biblioteca 3D |

## Decisions

- **Administrador do portal** é `is_superuser`. O primeiro nasce pelo comando `createsuperuser`. O admin do Django não é registrado.
- **`contas.Secao`** (`slug`, `nome`), criada por migração com: `artesaos`, `turismo`, `dinotour`, `reflorestamento`, `educacao` e `biblioteca-3d`.
- **`contas.Vinculo`** (`usuario`, `papel`, `secao`), único por conjunto. `papel` é `administrador`, `artesao` ou `guia`. Artesão só existe na seção `artesaos`, e guia só na `turismo`. A mesma pessoa pode ter vários vínculos.
- **Permissões avulsas** em `Usuario`: `pode_modelos_3d` e `pode_infografico`. Só o administrador do portal concede.
- **`contas/permissoes.py`** concentra as regras, e toda tela usa estas funções. Todas recebem um usuário e negam a quem está inativo ou não entrou:
  - `administra_portal(usuario)`
  - `administra_secao(usuario, slug)`: administrador do portal ou da seção
  - `pode_aprovar(usuario, slug)` e `pode_publicar(usuario, slug)`: quem administra a seção
  - `pode_cadastrar(usuario, papel, slug)`: `artesao` e `guia` por quem administra a seção; `administrador` só pelo administrador do portal
  - `pode_editar_infografico(usuario)`: administrador do portal ou `pode_infografico`
  - `pode_cadastrar_modelo(usuario)`: administrador do portal, da seção `biblioteca-3d` ou `pode_modelos_3d`
- **Cadastro de pessoas:** quem cadastra define uma senha provisória, e a pessoa é obrigada a trocá-la na primeira entrada (`deve_trocar_senha`). A senha nova precisa ser diferente da provisória. Sem isso, quem cadastra saberia a senha, e o log não provaria quem fez o quê. Para dar outro papel a quem já existe, basta o nome de usuário: a senha e os dados não mudam.
- **`contas.Perfil`** (`vinculo`, `nome_publico`, `apresentacao`): um por vínculo de artesão ou guia. Só guarda o que foi aprovado.
- **App `aprovacao`, modelo `Envio`** (`autor`, `secao`, `alvo` genérico, `dados` em JSON, `situacao`, `criado_em`, `decidido_por`, `decidido_em`). `situacao` é `pendente`, `aprovado` ou `recusado`. O conteúdo proposto fica no envio e só vai para o alvo na aprovação, por isso a versão aprovada continua no ar. Um envio novo do mesmo autor para o mesmo alvo substitui o pendente. Um envio decidido não muda mais.
- **`aprovacao/servicos.py`**: `enviar(autor, alvo, secao, dados)`, `aprovar(envio, quem)` e `recusar(envio, quem)`. As duas últimas lançam `PermissionDenied` para quem não pode aprovar e travam o registro durante a decisão. Cada modelo que aceita envio declara `CAMPOS_ENVIO`, e outro campo é recusado.
- **Senha provisória não acumula poder:** enquanto a pessoa não trocar a senha, uma conta que já existe não recebe papel de administrador nem permissão avulsa. Sem isso, quem cadastrou e ainda sabe a senha ganharia esse poder. A lista de pessoas mostra quem ainda não trocou.
- **Desativação:** `contas.servicos.salvar_permissoes(autor, pessoa, **campos)` trava os administradores do portal, confere de novo o autor no banco e lança `PermissionDenied` se ele não puder mais. Desativar encerra as sessões, e reativar não as traz de volta.
- **Alvo apagado:** `enviar` lança `aprovacao.servicos.AlvoInexistente` e não cria envio.
- **Papel removido:** o envio pendente daquele vínculo passa a `recusado`, com `decidido_por` igual a quem removeu.
- **Perfil válido:** `nome_publico` obrigatório, até 120 caracteres; `apresentacao` opcional, até 2.000.
- **Log:** ainda não existe. A issue do registro de atividades inclui as ações desta mudança.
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
| `/painel/vinculos/<id>/remover/` | tira o papel, só por POST | `pode_cadastrar` |
| `/painel/perfil/<id do vínculo>/` | edição do próprio perfil (`nome_publico`, `apresentacao`) | dono do vínculo |
| `/painel/aprovacoes/` | envios pendentes das seções que a pessoa administra | quem administra |
| `/painel/aprovacoes/<id>/aprovar/` e `/recusar/` | decisão, só por POST | `pode_aprovar` |

- **Respostas:** sem login, o painel redireciona para `/entrar/?next=...`. Com login e sem permissão, responde 403. Formulário inválido volta com código 200 e as mensagens. O campo `secao` recebe o slug.

## Risks / Trade-offs

- O administrador do portal não pode desativar a si mesmo, para o portal não ficar sem ninguém.
- Bloqueio após várias senhas erradas e recuperação por e-mail continuam como sugestões, fora desta mudança.
