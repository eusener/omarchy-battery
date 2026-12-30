# charge-limit Specification

## Purpose
Mostra o limite de carga realmente aplicado na bateria e permite controlá-lo, manualmente ou por uma regra automática que explica suas decisões.

## Requirements

### Requirement: Estado real do limite
O painel SHALL mostrar o estado aplicado no hardware (ligado, desligado ou carga completa única) e o percentual do limite. Uma configuração que não esteja em vigor MUST NOT ser apresentada como ativa.

#### Scenario: Limite oferecido, mas desligado
- **WHEN** o hardware oferece um limite de 80% e está carregando até 100%
- **THEN** o painel mostra o limite como desligado

#### Scenario: Hardware ou comando indisponível
- **WHEN** a bateria não aceita limite de carga ou o Omarchy instalado não oferece o controle
- **THEN** a seção de limite não é exibida e o restante do painel funciona

### Requirement: Controle manual
O painel SHALL permitir ligar o limite, desligá-lo e carregar até 100% uma única vez, sem pedir senha. Se a mudança falhar, o painel MUST mostrar o erro e o estado real.

#### Scenario: Carregar até 100% uma vez
- **WHEN** o usuário escolhe carregar até 100% uma vez
- **THEN** a bateria carrega até 100%
- **AND** o limite volta a valer ao completar a carga ou ao desconectar o carregador

#### Scenario: Mudança recusada
- **WHEN** o hardware recusa a mudança
- **THEN** o painel mostra o erro e mantém o estado lido do hardware

### Requirement: Modo automático opcional
O modo automático SHALL começar desligado e só ser ativado por uma ação do usuário. Ligar ou desligar o limite manualmente no painel MUST encerrar o modo automático.

#### Scenario: Instalação nova
- **WHEN** o plugin é instalado ou atualizado
- **THEN** o limite existente não é alterado

#### Scenario: Escolha manual com o automático ligado
- **WHEN** o usuário desliga o limite pelo painel com o modo automático ligado
- **THEN** o limite é desligado e o painel passa a indicar o modo manual

### Requirement: Regra de decisão automática
No modo automático e na tomada, o sistema SHALL ligar o limite após 24 horas de alimentação externa. Antes disso, MUST liberar 100% se ao menos 2 das últimas 5 sessões consideradas gastaram mais de 60 pontos percentuais, e ligar o limite caso contrário. Com menos de 3 sessões e menos de 24 horas na tomada, MUST manter o estado atual.

#### Scenario: Uso recente exige autonomia
- **WHEN** o carregador é conectado e 3 das últimas 5 sessões gastaram mais de 60 pontos percentuais
- **THEN** o sistema libera a carga até 100%

#### Scenario: Uso recente leve
- **WHEN** o carregador é conectado e nenhuma das últimas 5 sessões gastou mais de 60 pontos percentuais
- **THEN** o sistema liga o limite

#### Scenario: Muito tempo na tomada
- **WHEN** o notebook completa 24 horas na tomada
- **THEN** o sistema liga o limite, mesmo que o uso recente exija autonomia

#### Scenario: Histórico insuficiente
- **WHEN** a bateria tem 2 sessões registradas e está na tomada há 1 hora
- **THEN** o limite atual não é alterado

### Requirement: Sessões consideradas na regra
A regra SHALL considerar as últimas 5 sessões concluídas da bateria instalada com pelo menos 5 minutos de uso, somando a queda em uso e em suspensão. A sessão ativa MUST ficar fora.

#### Scenario: Queda durante a suspensão
- **WHEN** uma sessão concluída caiu 40 pontos em uso e 25 em suspensão
- **THEN** ela conta como uma sessão que gastou mais de 60 pontos

### Requirement: Contagem do tempo na tomada
O tempo na tomada SHALL incluir a suspensão com o carregador conectado e zerar quando houver uso na bateria. Período desligado ou sem leituras MUST NOT ser somado nem zerar a contagem, exceto se a carga tiver caído mais de 2 pontos percentuais nesse período.

#### Scenario: Suspensão noturna na tomada
- **WHEN** o notebook passa 14 horas ligado e 10 horas suspenso, sempre na tomada
- **THEN** a contagem chega a 24 horas e o limite é ligado

#### Scenario: Reinício na tomada
- **WHEN** o notebook com 20 horas contadas reinicia e continua na tomada com a mesma carga
- **THEN** a contagem continua a partir de 20 horas

#### Scenario: Uso na bateria não observado
- **WHEN** o notebook volta a ser lido na tomada com 15 pontos percentuais a menos
- **THEN** a contagem recomeça do zero

### Requirement: Momentos de decisão
O sistema SHALL avaliar a regra somente ao ativar o modo automático, ao iniciar já na tomada, ao conectar o carregador, ao completar 24 horas na tomada e ao terminar uma calibração. Uma carga completa única ou uma calibração em andamento MUST NOT ser interrompida.

#### Scenario: Mudança feita fora do painel
- **WHEN** o usuário altera o limite por outro comando com o modo automático ligado
- **THEN** a alteração é mantida até o próximo momento de decisão

#### Scenario: Carga completa única em andamento
- **WHEN** ocorre um momento de decisão durante uma carga completa única
- **THEN** o sistema não altera o limite

#### Scenario: Fim da carga completa única
- **WHEN** a carga completa única termina com o modo automático ligado
- **THEN** o limite volta a valer e permanece assim até o próximo momento de decisão

#### Scenario: Vários monitores
- **WHEN** o painel está carregado em dois monitores e o carregador é conectado
- **THEN** a decisão é aplicada uma única vez

### Requirement: Motivo da decisão visível
No modo automático, o painel SHALL informar em linguagem simples o motivo da última decisão.

#### Scenario: Carga liberada pelo uso
- **WHEN** o sistema libera 100% por causa do uso recente
- **THEN** o painel informa que as últimas sessões precisaram de mais carga
