# portal-de-teste Specification Delta

## ADDED Requirements

### Requirement: Publicação de teste separada

O repositório DEVE (MUST) descrever um portal de teste gratuito no Render, sem mudar a configuração do servidor definitivo.

Origem: decidido (Render grátis, só para testes); escolha do assistente (um serviço só, sem Nginx)

#### Scenario: Descrição do serviço

- **WHEN** o Render lê o `render.yaml`
- **THEN** encontra um serviço e um banco, os dois no plano grátis
- **AND** o banco não aceita conexão de fora

#### Scenario: Sem segredos

- **WHEN** alguém lê o `render.yaml`
- **THEN** a chave do Django é sorteada pelo Render e os dados do banco vêm do próprio banco
- **AND** nenhuma senha está escrita

#### Scenario: Servidor definitivo

- **WHEN** alguém lê o `compose.yaml` e o `Dockerfile`
- **THEN** nada do portal de teste está ligado neles

### Requirement: Estáticos sem Nginx

O portal DEVE (MUST) entregar o CSS, as fontes e o JavaScript sozinho quando a configuração pedir, e só nesse caso.

Origem: implícito

#### Scenario: Ligado

- **WHEN** o portal roda com `PORTAL_RENDER=1` e alguém pede um arquivo de `/static/`
- **THEN** o portal o entrega

#### Scenario: Desligado

- **WHEN** o portal roda sem essa variável
- **THEN** o portal não entrega `/static/`, que é do Nginx

### Requirement: Proteção sem Nginx

No Render, o portal DEVE (MUST) recusar sozinho o corpo grande demais, mandar os cookies só por HTTPS e pedir aos buscadores que não o listem.

Origem: escolha do assistente (achados da revisão de segurança)

#### Scenario: Corpo grande fora do painel

- **WHEN** alguém envia mais de 1 MB para um endereço fora do painel
- **THEN** o portal responde 413 sem ler o corpo

#### Scenario: Envio grande no painel

- **WHEN** o envio é para o painel
- **THEN** o limite é de 110 MB, o maior do Nginx

#### Scenario: Buscadores e cookies

- **WHEN** alguém abre o portal de teste
- **THEN** a resposta pede para não ser listada
- **AND** os cookies só viajam por HTTPS

#### Scenario: Servidor definitivo sem mudança

- **WHEN** o portal roda sem `PORTAL_RENDER`
- **THEN** nada disso muda

### Requirement: Recomeço a cada subida

O portal de teste DEVE (MUST) apagar tudo ao subir e carregar os dados fictícios, e nenhum outro portal DEVE (MUST) poder ser apagado assim.

Origem: decidido (os dados não precisam durar); escolha do assistente (apagar na subida)

#### Scenario: Subida

- **WHEN** o portal de teste sobe
- **THEN** o banco é esvaziado antes das migrações, e os realizadores do catálogo e os exemplos são carregados depois

#### Scenario: Portal que não é descartável

- **WHEN** alguém roda o comando que apaga tudo sem `PORTAL_DESCARTAVEL=1`, mesmo com os exemplos liberados
- **THEN** ele recusa e nada é apagado
