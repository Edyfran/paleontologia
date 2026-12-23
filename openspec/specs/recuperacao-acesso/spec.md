# recuperacao-acesso Specification

## Purpose

Permite devolver o acesso a quem esqueceu a senha e dificulta adivinhar a senha dos outros.

## Requirements

### Requirement: Redefinir a senha de outra pessoa

O portal DEVE (MUST) permitir que quem administra defina uma senha provisória para outra pessoa, que é obrigada a trocá-la na entrada seguinte.

Origem: sugestão adotada em 2026-12-23, aberta a mudança

#### Scenario: Administrador do portal redefine

- **WHEN** o administrador do portal define uma senha provisória para uma pessoa
- **THEN** a senha antiga deixa de valer e as sessões abertas dela terminam
- **AND** ela entra com a provisória e só consegue trocar a senha
- **AND** o log mostra quem redefiniu e de quem

#### Scenario: Administrador de seção redefine

- **WHEN** o administrador de artesãos define uma senha provisória para uma pessoa que só é artesã
- **THEN** a senha provisória passa a valer

#### Scenario: Pessoa com mais poder

- **WHEN** o administrador de uma seção tenta redefinir a senha de quem administra alguma seção, tem papel em outra seção, tem permissão avulsa ou administra o portal
- **THEN** o portal recusa e a senha continua a mesma

#### Scenario: Outros papéis

- **WHEN** um artesão tenta redefinir a senha de alguém
- **THEN** o portal recusa

### Requirement: Bloqueio após senhas erradas

O portal DEVE (MUST) bloquear por 15 minutos a entrada em uma conta a partir do endereço de rede que errou a senha dela 5 vezes.

Origem: sugestão adotada em 2026-12-23, aberta a mudança

#### Scenario: Várias senhas erradas

- **WHEN** alguém erra a senha de uma conta 5 vezes em menos de 15 minutos
- **THEN** a sexta tentativa é recusada, mesmo com a senha certa
- **AND** a mensagem diz para esperar

#### Scenario: Fim do bloqueio

- **WHEN** passam 15 minutos
- **THEN** a senha certa volta a entrar

#### Scenario: Dono da conta em outra rede

- **WHEN** alguém é bloqueado por errar a senha de uma conta
- **THEN** o dono da conta ainda entra a partir de outro endereço

#### Scenario: Tentativas de muitos endereços

- **WHEN** a mesma conta soma 30 erros em 15 minutos, vindos de vários endereços
- **THEN** a entrada nela é bloqueada para todos os endereços

#### Scenario: Conta que não existe

- **WHEN** alguém erra 5 vezes com um nome de usuário que não existe
- **THEN** as respostas são iguais às de uma conta que existe

### Requirement: Nome digitado protegido

O portal não DEVE (MUST NOT) guardar de forma legível o nome digitado em uma tentativa errada, porque às vezes a pessoa digita a senha no campo do nome.

Origem: escolha do projeto, aberta a mudança

#### Scenario: Tentativa errada

- **WHEN** alguém erra a senha
- **THEN** o que fica gravado no banco não permite ler o nome digitado
