# Design

## Context

Motivação em `proposal.md`; comportamento em `specs/`. Restrições que moldam a solução:

- O plugin é QML + Python (biblioteca padrão), sem build. `usage.py` roda a cada 30 s, uma vez por monitor, protegido por `flock`.
- `advance()` faz `samples[::2]` ao passar de 241 amostras. Cada estouro reduz de novo as antigas, então a resolução do começo cai exponencialmente. `UsageModel.bars()` só redistribui o que sobrou.
- O Omarchy 4.6 tem `omarchy-battery-limit` (`status|on|off|once`), que usa o UPower sem senha, e `omarchy-battery-status --shell`, que já devolve `limit_supported`, `limit_state` e `limit_end`. O serviço de bateria do shell religa o limite depois de `once` e continua ativo com este plugin.
- O UPower só oferece um par fixo (75–80% aqui). Seu `ChargeEndThreshold` mostra 80 mesmo com o limite desligado; quem diz a verdade é o sysfs, já tratado por `omarchy-battery-limit`.
- `tlp recalibrate` exige root e tomada, libera a carga completa, força a descarga e termina quando a bateria esvazia. A recarga ocorre depois que o comando sai. Ele só trata `SIGINT`: outro encerramento pode deixar `force-discharge` ligado.
- `omarchy-agent --prompt` abre o agente em um terminal. Alguns agentes são iniciados com permissões amplas (`qwen --yolo`, `claude --permission-mode auto`).

## Goals / Non-Goals

**Goals:**

- Manter a lógica de decisão em funções puras, testáveis com relógio e sysfs falsos.
- Reusar os comandos do Omarchy e do TLP em vez de escrever no sysfs, exceto na limpeza da descarga forçada.

**Non-Goals:**

- Serviço próprio instalado no sistema, regra polkit ou arquivo em `/etc`.
- Limites arbitrários, que exigiriam root.
- Previsão de horários de uso ou aprendizado de máquina.

## Decisions

### 1. Descartar a amostra menos informativa

Ao passar de 241 amostras, remover o ponto interno com o menor `p[i+1].elapsed - p[i-1].elapsed`. A primeira e a última nunca saem. Uma simulação com leituras a cada 30 s ficou dentro do limite de 5 minutos em 8 h.

*Alternativas:* guardar tudo faz o arquivo crescer sem limite; intervalos fixos exigem conhecer a duração antes.

`bars()` passa a dividir `elapsed` em 24 intervalos iguais e usar a última leitura de cada um. Sessões com menos de 24 leituras deixam intervalos vazios.

### 2. Detectar suspensão com `CLOCK_BOOTTIME`

`CLOCK_BOOTTIME - CLOCK_MONOTONIC` cresce só durante suspensão e hibernação e ignora mudanças no relógio. Ao retomar de uma hibernação, o kernel restaurado mantém o mesmo `boot_id`, por isso ela segue o mesmo caminho. Guardar essa diferença a cada leitura; um aumento de pelo menos 60 s registra `{elapsed, seconds, from, to}` na sessão. A lista é limitada a 50 itens; ao exceder, os dois mais próximos são somados. A variação de carga inclui até 30 s de uso acordado antes e depois, o que é aceitável.

Uma subida de até 2 pontos é tratada como oscilação da leitura, com consumo zero. Se a fonte mudou ou a carga subiu mais de 2 pontos, a suspensão fica sem consumo e a sessão termina na última leitura feita na bateria.

Consumo em suspensão é a soma de `from - to`; consumo em uso é a queda total menos essa soma, nunca abaixo de zero. O consumo médio é o consumo em uso dividido pelas horas de `elapsed`. Uma sessão é "dominada por suspensão" quando a queda total é positiva e mais da metade dela ocorreu em suspensão. O histórico resumido guarda essa soma por sessão.

Uma sessão é parcial quando o plugin não observou seu início na tomada. Depois de concluída, ela entra na média e na regra do limite como as demais, porque sua duração e queda foram medidas, embora possam subestimar o uso total.

*Alternativa:* ler o journal, que é mais lento e depende de permissão.

### 3. Identidade da bateria por hash

`battery.py` calcula `battery_id` como SHA-256 truncado de fabricante, modelo e série. A capacidade fica de fora, porque uma calibração ou o firmware pode alterá-la. Sem nenhum dos três campos, usa o nome do dispositivo. Dois dispositivos presentes com o mesmo identificador recebem também o nome.

Se um campo que existia faltar, o identificador anterior daquele dispositivo é mantido até duas leituras seguidas confirmarem a mudança. As sessões são indexadas por esse valor, com o nome atual guardado na sessão.

Duas baterias do mesmo modelo e sem série, usadas alternadamente, não podem ser distinguidas; o README registra essa limitação. O hash evita gravar a série em texto, mas não é anonimização: séries curtas podem ser descobertas por tentativa. Por isso ele também fica fora do diagnóstico.

### 4. Arquivo novo, sem migração

O histórico novo fica em `usage-v2.json`. O `usage.json` antigo não é lido nem alterado, porque não informa qual bateria gerou cada sessão. Isso elimina a cópia, a corrida entre monitores e o risco de a versão 1.1.0 sobrescrever o formato novo, que ela descartaria como inválido.

Um `usage-v2.json` inválido é renomeado para `usage-v2.invalid.json`, substituindo um anterior, sob a mesma trava usada na gravação. Se a renomeação falhar, nada é sobrescrito e `storage_error` é retornado.

*Alternativa:* reutilizar `usage.json` com cópia; exigiria tratar todas essas falhas.

### 5. Regra do limite em `limit.py`

`decide(context) -> (action, reason)` é pura e devolve `on`, `off` ou `keep`. O contexto traz as sessões da bateria, `ac_seconds`, o estado atual e a calibração ativa. Ordem de avaliação:

1. Não suportado, `once` ou calibrando → `keep`.
2. 24 h ou mais na tomada → `on`.
3. Menos de 3 sessões consideradas → `keep`.
4. Pelo menos 2 das últimas 5 com queda acima de 60 pontos → `off`.
5. Caso contrário → `on`.

O critério de 60 pontos corresponde a sair de 80% e chegar a 20%. Como mede a queda, e não a carga final, funciona também para sessões iniciadas em 80%. A queda em suspensão conta aqui, ao contrário da média: ela também consome a autonomia de que o usuário precisou.

`usage.py` acumula `ac_seconds`. Entre leituras do mesmo boot com até 90 s acordados, soma a diferença de `CLOCK_BOOTTIME`, que inclui a suspensão. Em outro boot ou após uma lacuna, preserva o valor sem somar. Zera em uso na bateria ou se a carga caiu mais de 2 pontos sem observação.

Com `force-discharge` ativo em `charge_behaviour`, `usage.py` trata a fonte como tomada, mesmo que o adaptador não informe `online` e a bateria apareça como `Discharging`. Assim a calibração não cria sessão nem zera `ac_seconds`; a queda de carga entre leituras também é ignorada enquanto houver uma calibração em andamento.

`triggers(previous, current)`, também pura, identifica os momentos de decisão da spec. O modo (`manual` ou `auto`) fica nas configurações do widget. A última decisão e o último evento tratado ficam em `limit.json`, sob `flock`, para que vários monitores não repitam a ação.

Depois de uma carga única, o serviço do Omarchy religa o limite. O plugin não reavalia nesse momento, para não desfazer o que o usuário acabou de ver acontecer.

*Alternativa:* reconciliar a cada 30 s. Foi rejeitada porque desfaria mudanças feitas pelo usuário em outro lugar.

### 6. Calibração oculta e movida

O teste completo reprovou porque o UPower suspendeu o notebook em 2%. O código fica no plugin atrás de `calibrationReleased: false`; o design, a spec e as tarefas pendentes estão na change `battery-calibration`.

### 7. Relatório único, prévia idêntica ao envio

`diagnose.py` monta o relatório e o pedido em um único texto de até 32 KiB. O QML guarda esse texto, mostra-o como `PlainText` e passa a mesma string ao agente em um único argumento. O limite por argumento no Linux é de 128 KiB.

Campos permitidos:

- **Bateria:** nome do dispositivo, fabricante, modelo, tecnologia, estado, percentual, ciclos, capacidades, saúde, desgaste, tensão, potência e temperatura.
- **Limite:** suporte, estado, percentuais, modo e motivo da última decisão.
- **Uso:** por sessão, início, duração, carga inicial e final, consumo médio e consumo em suspensão; por suspensão, duração e consumo.
- **Calibrações:** data, resultado e capacidade antes e depois.
- **Sistema:** modelo do notebook, versão do firmware, do kernel e do Omarchy, e perfil de energia.
- **Desligamentos abruptos:** data e última carga conhecida.

Um desligamento é normal quando as últimas 400 mensagens do gerenciador do sistema (PID 1) naquele boot contêm `Stopping Flush Journal to Persistent Storage` ou `Stopped target Basic System`. A primeira escolha, `Reached target Shutdown` e similares, errava 4 dos 12 boots deste notebook, porque o journal é encerrado antes; esta acerta todos, conferidos com `last -x`. Um boot sem nenhuma mensagem do PID 1 fica fora da contagem, pois indica falta de acesso. São avaliados os últimos 10. A carga conhecida vem da sessão encerrada mais próxima, até 2 minutos antes.

O agente vem de `omarchy-default-agent`. No envio, ele é lido de novo; se mudou, a prévia é atualizada e pede outra confirmação. O envio usa `omarchy-agent --agent <id> --prompt <texto>`, para abrir exatamente o agente confirmado.

`pt` e `pt-BR` usam o pedido em português; `en`, em inglês. Outros idiomas usam o texto em inglês e pedem a resposta no idioma configurado.

### 8. Interface

O limite fica logo depois dos perfis de energia, como no painel original. Diagnóstico e calibração ficam depois da condição da bateria. Confirmação e prévia abrem dentro do painel, sem janela nova, e todos os controles entram na navegação por teclado. Seguem `DESIGN.md`, `qs.Ui` e os três catálogos `i18n/`.

## Risks / Trade-offs

- [Um agente com permissões amplas pode ignorar o pedido de só explicar] → Informar na prévia que ele abre com as permissões configuradas no Omarchy. O plugin não consegue impor esse limite.
- [Ligar o limite com a bateria em 100% não a descarrega] → O texto do painel diz que o limite vale para as próximas cargas.
- [Omarchy anterior ao 4.6 não tem o controle de limite] → Ocultar a seção e documentar a versão necessária.
- [O argumento do agente é visível a processos locais e pode ficar no histórico do agente] → O relatório não contém dados identificáveis, e a prévia avisa sobre o histórico.

## Migration Plan

1. Implementar e validar na ordem gráfico, limite, diagnóstico e calibração. Cada etapa funciona sem a seguinte.
2. Atualizar a cópia em `~/.config/omarchy/plugins/eusener.power` somente depois dos testes. A instalação atual não é um clone Git.
3. Para voltar, reinstalar a versão 1.1.0; ela usa o `usage.json` original, e o `usage-v2.json` pode ficar ou ser apagado. Antes, cancelar qualquer calibração e escolher o limite desejado, que permanece como estiver.
