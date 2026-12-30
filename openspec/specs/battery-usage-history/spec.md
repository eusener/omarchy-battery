# battery-usage-history Specification

## Purpose
Mede o uso real fora da tomada, por bateria física, e mostra como a carga caiu ao longo do tempo sem inventar nem esconder leituras.

## Requirements

### Requirement: Amostras cobrem toda a sessão
O sistema SHALL limitar a quantidade de amostras guardadas por sessão e, ao descartar amostras, MUST preservar a primeira, a última e uma distribuição aproximadamente uniforme ao longo do tempo de uso.

#### Scenario: Sessão longa
- **WHEN** uma sessão de 8 horas é registrada com leituras a cada 30 segundos
- **THEN** nenhum intervalo entre amostras vizinhas ultrapassa 5 minutos
- **AND** a primeira e a última leitura continuam presentes

#### Scenario: Sessão curta
- **WHEN** a sessão ainda não atingiu o limite de amostras
- **THEN** todas as leituras observadas são mantidas

### Requirement: Gráfico em intervalos iguais de tempo
O gráfico SHALL dividir o tempo de uso em até 24 intervalos iguais e mostrar em cada um o percentual da última leitura real do intervalo. Intervalos sem leitura MUST ficar vazios.

#### Scenario: Sessão com leituras contínuas
- **WHEN** uma sessão de 8 horas tem leituras em todo o período
- **THEN** o gráfico mostra 24 barras de mesma largura, da carga inicial até a atual

#### Scenario: Intervalo sem leitura
- **WHEN** um intervalo não contém nenhuma leitura
- **THEN** o espaço correspondente fica vazio, sem valor estimado

### Requirement: Consumo em suspensão identificado
O sistema SHALL registrar cada suspensão ou hibernação ocorrida durante uma sessão, com duração e variação de carga, sem somá-la ao tempo de uso. A detecção MUST ser independente de mudanças no relógio do sistema.

#### Scenario: Suspensão com perda de carga
- **WHEN** o notebook fica suspenso por 5 horas fora da tomada e a carga cai de 53% para 46%
- **THEN** o tempo de uso não aumenta em 5 horas
- **AND** o gráfico marca o momento da suspensão
- **AND** o painel informa 5 horas de suspensão e 7 pontos percentuais consumidos

#### Scenario: Ajuste do relógio
- **WHEN** a hora do sistema é alterada sem que haja suspensão
- **THEN** nenhuma suspensão é registrada

### Requirement: Mudança de energia durante a suspensão
Se a alimentação mudar ou a carga subir mais de 2 pontos percentuais durante uma suspensão, o sistema SHALL encerrar a sessão com a última leitura feita na bateria e MUST NOT atribuir consumo a essa suspensão.

#### Scenario: Carregador conectado durante a suspensão
- **WHEN** o notebook suspende na bateria com 40% e acorda na tomada com 70%
- **THEN** a sessão termina com 40% e a suspensão fica sem consumo atribuído

#### Scenario: Recarga completa entre duas leituras na bateria
- **WHEN** o notebook suspende na bateria com 40% e acorda na bateria com 90%
- **THEN** a sessão anterior termina com 40% e uma nova sessão parcial começa com 90%

### Requirement: Consumo médio da sessão
O painel SHALL mostrar o consumo médio da sessão em pontos percentuais por hora de uso, descontando a queda ocorrida em suspensão. O valor MUST aparecer somente após 5 minutos de uso e pelo menos 1 ponto percentual consumido em uso.

#### Scenario: Sessão com suspensão
- **WHEN** a sessão tem 4 horas de uso e caiu 47 pontos, 7 deles em suspensão
- **THEN** o painel mostra 10% por hora

#### Scenario: Leituras insuficientes
- **WHEN** a sessão tem 2 minutos de uso
- **THEN** o painel indica que o consumo médio ainda não está disponível

### Requirement: Histórico separado por bateria física
O sistema SHALL associar sessões e médias à bateria física, e não apenas ao nome do dispositivo. O número de série MUST NOT ser gravado em texto legível no histórico.

#### Scenario: Troca de bateria
- **WHEN** a bateria em `BAT0` é substituída por outra
- **THEN** a sessão ativa da bateria anterior é encerrada
- **AND** o painel mostra somente as sessões e a média da bateria instalada

#### Scenario: Retorno da bateria anterior
- **WHEN** uma bateria já registrada volta a ser instalada
- **THEN** o histórico dela volta a ser exibido

#### Scenario: Driver sem identificação
- **WHEN** o driver não informa fabricante, modelo nem número de série
- **THEN** o histórico é associado ao nome do dispositivo

#### Scenario: Falha momentânea de identificação
- **WHEN** um campo de identificação antes presente falta em uma única leitura
- **THEN** a sessão continua associada à mesma bateria

#### Scenario: Duas baterias instaladas
- **WHEN** o notebook tem duas baterias internas
- **THEN** cada uma mantém sessões e médias próprias

### Requirement: Média representa tempo de uso
A média entre recargas SHALL considerar as últimas 10 sessões concluídas da bateria com pelo menos 5 minutos de uso. Sessões em que mais da metade do consumo ocorreu em suspensão MUST ficar fora da média.

#### Scenario: Sessão dominada por suspensão
- **WHEN** uma sessão de 5 minutos de uso cai de 92% para 33%, quase tudo durante a suspensão
- **THEN** ela não altera a média entre recargas

#### Scenario: Sessão sem consumo medido
- **WHEN** uma sessão de 6 minutos termina com o mesmo percentual do início
- **THEN** ela entra na média

### Requirement: Sessões parciais
Uma sessão cujo início não foi observado SHALL ser indicada como parcial. Depois de concluída, ela MUST seguir as mesmas condições das demais na média e na regra do limite.

#### Scenario: Plugin iniciado fora da tomada
- **WHEN** o plugin inicia com o notebook já na bateria
- **THEN** a sessão é indicada como parcial
- **AND** entra na média depois de concluída, se tiver pelo menos 5 minutos de uso

### Requirement: Dados antigos permanecem intocados
O sistema SHALL iniciar um histórico vazio em arquivo próprio e MUST NOT alterar nem apagar o arquivo da versão anterior, nem atribuir suas sessões à bateria instalada.

#### Scenario: Primeira execução após atualizar
- **WHEN** o plugin atualizado encontra somente o histórico da versão anterior
- **THEN** o arquivo antigo continua idêntico
- **AND** o painel pede que o carregador seja desconectado para iniciar um novo registro

#### Scenario: Retorno à versão anterior
- **WHEN** a versão anterior do plugin volta a ser usada
- **THEN** ela lê o próprio histórico sem nenhuma conversão

### Requirement: Falhas de armazenamento visíveis
Se o histórico não puder ser gravado, o painel SHALL informar a falha e continuar mostrando as leituras atuais. Um histórico corrompido ou de formato desconhecido MUST ser preservado à parte antes de iniciar outro.

#### Scenario: Pasta sem permissão de escrita
- **WHEN** o histórico não pode ser gravado
- **THEN** o painel mostra o erro de armazenamento e as leituras atuais

#### Scenario: Arquivo corrompido
- **WHEN** o histórico não pode ser interpretado
- **THEN** o conteúdo original é preservado com outro nome e um histórico vazio é iniciado
