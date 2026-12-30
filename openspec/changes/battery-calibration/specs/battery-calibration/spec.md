# Spec Delta

## Purpose

Conduz um ciclo completo de descarga e recarga para que o controlador reestime a capacidade da bateria, com segurança e sem exigir acompanhamento constante.

## ADDED Requirements

### Requirement: Liberação após teste real
A calibração SHALL permanecer oculta até que uma calibração completa seja aprovada em um notebook real. A aprovação MUST exigir descarga concluída sem suspensão nem desligamento, descarga forçada desligada ao final, recarga até 100% e limite anterior restaurado.

#### Scenario: Teste ainda não aprovado
- **WHEN** o plugin é usado antes da aprovação
- **THEN** o painel não oferece a calibração

### Requirement: Disponibilidade e pré-condições
O painel SHALL oferecer a calibração somente quando a ferramenta necessária estiver instalada e a bateria aceitar descarga forçada. O início MUST exigir alimentação externa conectada.

#### Scenario: Ferramenta ausente
- **WHEN** a ferramenta de calibração não está instalada
- **THEN** o painel informa o que falta e não oferece o início

#### Scenario: Fora da tomada
- **WHEN** o usuário tenta calibrar sem o carregador conectado
- **THEN** a calibração não começa e o painel pede para conectar o carregador

### Requirement: Confirmação informada
Antes de começar, o sistema SHALL explicar que a bateria será descarregada por completo e recarregada, que o processo leva horas, que o carregador deve ficar conectado e que a senha será pedida. A calibração MUST NOT começar sem confirmação.

#### Scenario: Usuário desiste
- **WHEN** o usuário fecha a confirmação ou cancela o pedido de senha
- **THEN** nada muda na bateria e nenhuma calibração é registrada

### Requirement: Progresso visível
Durante a calibração, o painel SHALL mostrar a fase (descarregando ou recarregando), o percentual atual e uma estimativa de tempo quando houver potência medida. Fechar o painel ou recarregar o shell MUST NOT interromper o processo.

#### Scenario: Painel reaberto
- **WHEN** o usuário fecha e reabre o painel durante a descarga
- **THEN** a fase e o percentual atuais são exibidos

### Requirement: Encerramento seguro da descarga
Ao terminar, falhar ou ser cancelada, a descarga SHALL deixar a bateria fora da descarga forçada, mesmo que o shell não esteja em execução.

#### Scenario: Cancelamento na descarga
- **WHEN** o usuário cancela durante a descarga
- **THEN** a descarga forçada termina e a bateria volta a carregar
- **AND** o resultado é registrado como cancelado

#### Scenario: Carregador desconectado na descarga
- **WHEN** o carregador é desconectado durante a descarga
- **THEN** a descarga forçada termina sem pedir senha
- **AND** o resultado é registrado como incompleto, com o motivo

#### Scenario: Falha do processo
- **WHEN** o processo de calibração é encerrado de forma inesperada
- **THEN** a descarga forçada é desligada sem ação do usuário

### Requirement: Recuperação após desligamento abrupto
Se o computador desligar ou reiniciar durante a descarga, o sistema SHALL registrar a calibração como incompleta na próxima execução. Se a descarga forçada ainda estiver ativa, o painel MUST alertar e oferecer desligá-la, com pedido de senha.

#### Scenario: Descarga forçada ainda ativa
- **WHEN** o plugin inicia sem calibração em andamento e a descarga forçada está ativa
- **THEN** o painel mostra um alerta com a ação para desligá-la

### Requirement: Fase de recarga
A recarga SHALL terminar quando a bateria chegar a 100% ou for informada como cheia. Ela MUST continuar após reiniciar o computador na tomada e terminar como incompleta se o carregador ficar desconectado em duas leituras seguidas ou se 12 horas passarem sem carga completa.

#### Scenario: Cancelamento na recarga
- **WHEN** o usuário encerra a calibração durante a recarga
- **THEN** o resultado é registrado como cancelado, sem pedir senha, e a carga segue o limite restaurado

#### Scenario: Reinício durante a recarga
- **WHEN** o computador reinicia na tomada durante a recarga
- **THEN** a calibração continua na fase de recarga

#### Scenario: Shell parado ao completar
- **WHEN** a carga chega a 100% com o shell parado
- **THEN** a calibração é concluída na próxima execução do plugin

### Requirement: Limite anterior restaurado
O sistema SHALL guardar o limite antes da calibração e restaurá-lo em qualquer encerramento: concluída, incompleta ou cancelada. Se havia uma carga completa única em andamento, MUST restaurar o limite ligado.

#### Scenario: Calibração incompleta
- **WHEN** a calibração termina como incompleta e o limite estava ligado antes
- **THEN** o limite volta a ficar ligado

#### Scenario: Limite desligado antes
- **WHEN** a calibração termina no modo manual e o limite estava desligado antes
- **THEN** o limite continua desligado

#### Scenario: Modo automático ligado
- **WHEN** a calibração termina com o modo automático ligado
- **THEN** a regra automática é avaliada após a restauração e sua decisão prevalece

#### Scenario: Falha ao restaurar
- **WHEN** o limite não pode ser restaurado
- **THEN** o painel mostra o erro e uma nova tentativa é feita na próxima leitura

### Requirement: Suspensão evitada na descarga
O sistema SHALL impedir a suspensão por inatividade ou por fechamento da tampa durante a fase de descarga e liberar esse bloqueio ao final dela.

#### Scenario: Notebook ocioso
- **WHEN** o tempo de inatividade configurado passa durante a descarga
- **THEN** o notebook continua ligado e a descarga prossegue

### Requirement: Resultado registrado
Ao concluir a recarga, o sistema SHALL registrar data, resultado e capacidade máxima antes e depois. O painel MUST apresentar a diferença como nova estimativa do controlador, e não como recuperação da bateria.

#### Scenario: Calibração concluída
- **WHEN** a bateria chega a 100% depois da descarga completa
- **THEN** o painel mostra a data e a capacidade máxima antes e depois

### Requirement: Calibração não conta como uso
A descarga forçada na tomada SHALL ficar fora das sessões, da média entre recargas e da regra automática do limite.

#### Scenario: Histórico após calibrar
- **WHEN** uma calibração é concluída sem desconectar o carregador
- **THEN** nenhuma sessão nova aparece no histórico de uso
- **AND** o tempo contado na tomada não é zerado
