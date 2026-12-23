# padrao-visual Specification

## Purpose

Fixa a aparência do portal, para que uma tela nova, ou o portal inteiro refeito, fique igual ao que existe.

## Requirements

### Requirement: Mesma identidade em todas as telas

As telas públicas e o painel DEVEM (MUST) usar a paleta, as fontes e as formas definidas no design desta capacidade.

Origem: decidido (visual igual ao do site em Astro)

#### Scenario: Tela nova

- **WHEN** alguém cria uma tela
- **THEN** ela usa as cores e as fontes do tema, sem cor nem fonte escrita à parte

### Requirement: Um lugar só para cores e fontes

As cores, as fontes e os tamanhos do tema DEVEM (MUST) ficar em um arquivo só.

Origem: implícito

#### Scenario: Troca da identidade

- **WHEN** alguém muda o valor de uma cor nesse arquivo e monta o visual de novo
- **THEN** a cor muda nas telas públicas e no painel

### Requirement: Artes guardadas no repositório

As imagens que fazem parte do visual DEVEM (MUST) ficar no repositório, com o caminho de cada uma listado no design.

Origem: decidido

#### Scenario: Refazer o portal

- **WHEN** alguém refaz o portal a partir da especificação
- **THEN** encontra pela lista todas as artes de que precisa

### Requirement: Uso pelo teclado

Todo link, botão e campo DEVE (MUST) mostrar com clareza quando está em foco, e toda página DEVE (MUST) começar com um atalho para o conteúdo.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Foco

- **WHEN** alguém percorre uma página com a tecla Tab
- **THEN** o item em foco tem um contorno visível
- **AND** nas páginas públicas e no painel, o primeiro item é "Pular para o conteúdo"

### Requirement: Erro ligado ao campo

Um formulário com erro DEVE (MUST) mostrar a mensagem junto do campo e ligá-la a ele para leitores de tela.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Campo errado

- **WHEN** alguém envia um formulário do painel com um campo errado
- **THEN** a mensagem aparece junto do campo
- **AND** um leitor de tela lê a mensagem ao chegar ao campo

### Requirement: Exclusão em dois passos

No painel, excluir DEVE (MUST) pedir uma confirmação que diz o que vai acontecer.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Excluir

- **WHEN** alguém toca em "Excluir"
- **THEN** a tela explica a consequência e mostra "Confirmar exclusão"
- **AND** nada é apagado antes do segundo toque
