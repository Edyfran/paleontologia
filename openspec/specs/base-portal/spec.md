# base-portal Specification

## Purpose

Dá ao portal um projeto que roda igual no desenvolvimento, nos testes e no servidor, sem segredos no repositório.

## Requirements

### Requirement: Página inicial

O portal DEVE (MUST) responder na raiz com uma página em português do Brasil.

Origem: implícito

#### Scenario: Visita à raiz

- **WHEN** um visitante abre `/`
- **THEN** a página abre com sucesso, com o idioma `pt-BR` e o nome do portal

#### Scenario: Sem arquivos de terceiros

- **WHEN** um visitante abre `/`
- **THEN** nenhum estilo, script ou fonte vem de outro domínio

### Requirement: HTMX só onde é usado

Uma página que não usa HTMX DEVE (MUST) ser HTML comum, sem carregar o arquivo dele.

Origem: decidido

#### Scenario: Página sem HTMX

- **WHEN** alguém abre uma página que não tem nenhum recurso do HTMX
- **THEN** ela não carrega o arquivo do HTMX

### Requirement: Verificação de saúde

O portal DEVE (MUST) informar em `/saude/` se está funcionando e se alcança o banco.

Origem: implícito

#### Scenario: Banco no ar

- **WHEN** o banco responde e alguém abre `/saude/`
- **THEN** a resposta tem código 200

#### Scenario: Banco fora do ar

- **WHEN** o banco não responde e alguém abre `/saude/`
- **THEN** a resposta tem código 503
- **AND** a resposta não mostra endereço, usuário nem mensagem de erro do banco

### Requirement: Configuração por ambiente

O portal DEVE (MUST) ler segredos e endereços de variáveis de ambiente e não DEVE (MUST) iniciar sem os obrigatórios.

Origem: implícito

#### Scenario: Falta a chave secreta

- **WHEN** o portal inicia sem `DJANGO_SECRET_KEY`
- **THEN** ele não inicia e diz qual variável falta

#### Scenario: Falta a senha do banco

- **WHEN** o portal inicia sem `POSTGRES_PASSWORD`
- **THEN** ele não inicia e diz qual variável falta

#### Scenario: Modo de depuração

- **WHEN** o portal inicia sem `DJANGO_DEBUG`
- **THEN** o modo de depuração fica desligado

### Requirement: Nenhuma conta pronta

O portal DEVE (MUST) começar sem nenhum usuário cadastrado.

Origem: implícito

#### Scenario: Banco novo

- **WHEN** as migrações rodam em um banco vazio
- **THEN** não existe nenhum usuário

### Requirement: Usuário próprio do portal

O portal DEVE (MUST) usar um modelo de usuário próprio desde a primeira migração.

Origem: implícito

#### Scenario: Modelo ativo

- **WHEN** o projeto carrega
- **THEN** o modelo de usuário em uso é `contas.Usuario`

#### Scenario: Migrações em dia

- **WHEN** alguém verifica as migrações
- **THEN** nenhuma mudança de modelo está sem migração

### Requirement: Três contêineres

O portal DEVE (MUST) subir com banco, Django e Nginx pelo Docker Compose, e somente o Nginx DEVE (MUST) ficar acessível de fora.

Origem: implícito

#### Scenario: Serviços

- **WHEN** alguém lê a configuração do Compose
- **THEN** existem exatamente os serviços `banco`, `web` e `nginx`
- **AND** só o `nginx` publica porta

#### Scenario: Dados preservados

- **WHEN** os contêineres são recriados
- **THEN** banco e arquivos enviados continuam, porque ficam em volumes

### Requirement: Usuário do banco sem superpoderes

O portal DEVE (MUST) conectar ao banco com um usuário próprio, sem superusuário e sem poder criar bancos ou usuários.

Origem: implícito

#### Scenario: Usuário do portal

- **WHEN** os contêineres sobem com um banco novo
- **THEN** o portal conecta com o usuário de `POSTGRES_USER`
- **AND** esse usuário não é superusuário, não cria bancos e não cria usuários

#### Scenario: Senha do superusuário

- **WHEN** alguém lê a configuração do Compose
- **THEN** a senha do superusuário do banco é outra variável, e o serviço `web` não a recebe

### Requirement: Arquivos enviados não são públicos por si

Um arquivo enviado só DEVE (MUST) sair do servidor depois que o portal conferir que quem pede pode vê-lo.

Origem: implícito

#### Scenario: Endereço direto

- **WHEN** alguém tenta abrir um arquivo pelo caminho dele no disco, em `/media/`
- **THEN** o portal não o entrega

#### Scenario: Entrega no servidor

- **WHEN** um visitante pede um arquivo publicado
- **THEN** o Django confere o pedido e o Nginx entrega o arquivo

### Requirement: Limites de envio

O Nginx DEVE (MUST) limitar o tamanho e a quantidade dos envios, e o portal não DEVE (MUST NOT) receber arquivo de quem não entrou.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Envio sem login

- **WHEN** um visitante sem login envia um arquivo para uma tela do painel
- **THEN** o portal pede login sem ler o arquivo

#### Scenario: Muitos envios

- **WHEN** o mesmo endereço de rede passa do limite de pedidos nas telas de envio
- **THEN** o Nginx responde 429

### Requirement: Imagens sem metadados

Toda foto enviada DEVE (MUST) ser regravada sem metadados, para não publicar a localização de quem fotografou, e o original não DEVE (MUST NOT) ser guardado.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Foto de celular

- **WHEN** alguém envia uma foto com a localização gravada
- **THEN** o arquivo guardado não traz a localização

#### Scenario: Arquivo que não é imagem

- **WHEN** alguém envia outro arquivo com nome de imagem
- **THEN** o portal recusa e explica o motivo

### Requirement: Limpeza dos arquivos que sobram

O portal DEVE (MUST) ter um comando que apaga os arquivos que nenhum cadastro usa, sem tocar nos outros.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Sobra de uma falha

- **WHEN** o comando roda e há um arquivo antigo que nenhum cadastro usa
- **THEN** ele é apagado
- **AND** os arquivos em uso e os enviados há pouco continuam
