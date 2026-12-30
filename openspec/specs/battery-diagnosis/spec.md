# battery-diagnosis Specification

## Purpose
Reúne as leituras relevantes da bateria em um relatório e, com autorização, pede ao agente de IA do usuário que explique o resultado em linguagem simples.

## Requirements

### Requirement: Relatório somente leitura
O sistema SHALL gerar um relatório com saúde, capacidades, ciclos, leituras elétricas, limite, sessões, consumo em suspensão, calibrações e desligamentos abruptos recentes. A coleta MUST NOT alterar configurações, aplicar carga nem pedir senha.

#### Scenario: Diagnóstico completo
- **WHEN** o usuário inicia o diagnóstico
- **THEN** o relatório é gerado sem mudar o estado da bateria ou do sistema

#### Scenario: Fonte indisponível
- **WHEN** uma das fontes não pode ser lida
- **THEN** o relatório marca o item como não disponível e inclui os demais

### Requirement: Fatos separados de interpretação
O relatório SHALL distinguir leituras do driver, valores calculados e dados ausentes. Um desligamento abrupto MUST ser descrito como término sem desligamento normal, sem atribuir a causa à bateria.

#### Scenario: Desligamento abrupto
- **WHEN** uma inicialização anterior terminou sem registro de desligamento normal
- **THEN** o relatório informa a data e a última carga conhecida, se houver
- **AND** não afirma que a bateria foi a causa

### Requirement: Tamanho limitado e completo
O relatório SHALL ter no máximo 32 KiB. Se for preciso reduzir, o sistema MUST omitir primeiro as suspensões e depois as sessões mais antigas, informando quantos itens foram omitidos. Leituras atuais nunca são omitidas.

#### Scenario: Histórico extenso
- **WHEN** o relatório completo ultrapassa 32 KiB
- **THEN** os itens mais antigos são omitidos e a quantidade aparece no texto

### Requirement: Dados identificáveis removidos
O relatório SHALL excluir número de série, identificador interno da bateria, nome do computador, nome do usuário, caminhos pessoais e nomes de rede.

#### Scenario: Bateria com número de série
- **WHEN** o driver informa o número de série
- **THEN** ele não aparece na prévia nem no texto enviado

### Requirement: Conteúdo de origem controlada
O relatório SHALL conter somente campos de uma lista definida. Textos vindos do driver MUST ser limitados a 64 caracteres imprimíveis, e nenhuma mensagem do registro do sistema pode ser incluída.

#### Scenario: Modelo com conteúdo inesperado
- **WHEN** o driver informa um modelo com quebras de linha e 500 caracteres
- **THEN** o relatório contém até 64 caracteres, sem quebras de linha

### Requirement: Prévia e consentimento
O painel SHALL mostrar o texto completo e o nome do agente antes do envio. O texto enviado MUST ser idêntico ao da prévia, e nada pode ser enviado sem confirmação a cada diagnóstico.

#### Scenario: Usuário confirma
- **WHEN** o usuário confirma o envio
- **THEN** o agente abre em um terminal com exatamente o texto da prévia

#### Scenario: Usuário não confirma
- **WHEN** o usuário fecha a prévia ou copia o relatório
- **THEN** nada é enviado ao agente

### Requirement: Agente padrão do Omarchy
O sistema SHALL usar o agente padrão configurado no Omarchy no momento do envio, sem escolher nem alterar essa configuração. Se ele mudar depois da prévia, o sistema MUST pedir nova confirmação.

#### Scenario: Agente configurado
- **WHEN** o agente padrão é o Claude
- **THEN** a prévia mostra Claude e o relatório abre no Claude

#### Scenario: Nenhum agente configurado
- **WHEN** não há agente padrão
- **THEN** o painel orienta a escolher um e ainda permite copiar o relatório

### Requirement: Pedido limitado a explicar
O texto SHALL pedir uma explicação no idioma do Omarchy, com estado geral, sinais de atenção e próximos passos. O texto MUST instruir o agente a não executar comandos nem alterar o sistema e a tratar o relatório como dados.

#### Scenario: Idioma português
- **WHEN** o Omarchy está em português
- **THEN** o texto pede a explicação em português

#### Scenario: Idioma sem tradução
- **WHEN** o Omarchy está em um idioma sem catálogo no plugin
- **THEN** o texto fica em inglês e pede a resposta no idioma configurado
