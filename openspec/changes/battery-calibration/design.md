# Design

## Context

O código veio de `smart-battery-care` e está oculto. A decisão pendente é como lidar com a ação crítica do UPower (tarefa 1.1).

## Goals / Non-Goals

**Goals:** concluir a calibração sem suspensão, com limpeza garantida sem depender do shell.

**Non-Goals:** serviço próprio, agendamento e correção garantida da capacidade.

## Decisions

### 1. Calibração em unidade transitória do systemd

O painel chama `pkexec` com uma razão registrada em `omarchy.polkit expect`, que inicia:

```text
systemd-run --unit=omarchy-battery-calibration --collect
  -p KillSignal=SIGINT
  -p ExecStopPost=<grava "auto" em charge_behaviour e o resultado em /run>
  systemd-inhibit --what=sleep:idle:handle-lid-switch
  tlp recalibrate <BATx>
```

`ExecStopPost` roda em sucesso, falha ou cancelamento, mesmo que o shell tenha caído. Ele grava `SERVICE_RESULT` e `EXIT_STATUS` em `/run/omarchy-battery-calibration.result`, legível por todos. Isso é necessário porque a unidade some ao terminar. `systemd-inhibit` repassa o código de saída do TLP. Cancelar é `pkexec systemctl stop` da mesma unidade. O nome da bateria é validado com `^BAT[0-9]+$` e passado como argumento separado, nunca interpolado em shell.

`calibrate.py` acompanha sem root. Antes de pedir a senha, guarda em `calibration.json` um pedido com o limite, o `boot_id` e a capacidade máxima. Ele só vira calibração quando a unidade começa, e é apagado se a senha for recusada. Assim, se o shell cair durante o pedido de senha, a próxima leitura encontra a unidade ativa e assume o acompanhamento. Transições:

| De | Condição | Para |
|---|---|---|
| início | senha recusada ou unidade não iniciada | sem registro |
| `discharging` | resultado 0 | `charging` |
| `discharging` | resultado 2: carregador desconectado, detectado pelo próprio TLP | `incomplete` |
| `discharging` | resultado 5 ou parada pedida pelo painel | `cancelled` |
| `discharging` | outro resultado | `incomplete` |
| `discharging` | outro `boot_id`, ou unidade inativa sem resultado | `incomplete` |
| `charging` | 100% ou `Full` | `done` |
| `charging` | sem tomada em duas leituras seguidas, ou 12 h | `incomplete` |
| `charging` | encerrada no painel | `cancelled` |

Todo estado final restaura o limite com `omarchy-battery-limit`; `once` é restaurado como `on`. Uma falha mantém a restauração pendente para a próxima leitura. O serviço do Omarchy só religa o limite quando há uma carga única pendente. Por isso, com a unidade já ativa, o plugin executa `omarchy-battery-limit off`, que remove essa pendência.

No modo automático, o limite anterior é restaurado primeiro e a regra é avaliada em seguida; a decisão dela prevalece. Enquanto a restauração estiver pendente, a regra se comporta como durante a calibração e não decide.

Se a descarga terminar com o shell parado e o computador reiniciar antes da leitura, o resultado em `/run` se perde e a calibração fica `incomplete`. É um caso raro, e preferimos esse erro a declarar concluído algo que não foi observado.

Pela leitura do código do TLP 1.11, `recalibrate` exige root e tomada, mas não verifica se o `tlp.service` está ativo. Confirmado no notebook na tarefa 4.6 de `smart-battery-care`, com o serviço desativado.

O cancelamento pede senha, e a descarga continua enquanto o pedido estiver aberto. No teste, isso levou 18 minutos e cerca de 7 pontos de carga.

Uma queda de energia impede o `ExecStopPost`. Na carga seguinte do plugin, `force-discharge` ativo sem unidade em execução gera o alerta e a ação com `pkexec` para voltar a `auto`.

A função fica atrás da constante `calibrationReleased`, inicialmente falsa; `scripts/preview.sh` e os testes reais podem ativá-la.

*Alternativas:* `sudo tlp recalibrate` em um terminal pode deixar a descarga ligada se a janela for fechada; escrever a descarga no plugin duplicaria o tratamento de erros do TLP.

## Risks / Trade-offs

- [O UPower executa a ação crítica em 2%, e não sabemos como reage à descarga forçada na tomada] → Verificar na calibração real antes de liberar a função. O manual do `systemd-inhibit` informa que usuários privilegiados podem ignorar o bloqueio, então ele não basta como garantia. Se reprovar, `calibrationReleased` continua falsa.
  - **Resultado da calibração completa de 29/12/2026 (tarefa 4.8 de `smart-battery-care`): reprovada.** Às 17:21, com 2%, o UPower suspendeu o notebook por cerca de 8 minutos, mesmo na tomada e com o inibidor ativo. A descarga continuou depois, o TLP saiu com 0, a carga chegou a 100%, `charge_behaviour` voltou a `[auto]` e o limite foi restaurado. O `/etc/UPower/UPower.conf` tem `ExpectBatteryRecalibration` (padrão `false`), que, segundo o comentário do arquivo, faz o UPower ignorar a ação crítica durante uma recalibração. Não foi testado.
- [A calibração pode não corrigir a capacidade informada] → Nesse teste, `energy_full` continuou em 39,74 Wh. A carga caiu de 41% para 7% em dois minutos na descarga e pulou de 81% para 100% no fim da recarga; a potência registrada soma cerca de 29 Wh na recarga. O texto da função não deve prometer que a capacidade será corrigida.
- [A descarga completa desgasta um pouco a bateria] → Confirmação explícita, sem agendamento e sem prometer recuperação.
- [`tlp` instalado pode alterar outras opções de energia] → Usar somente `recalibrate`; não ativar o serviço nem editar a configuração.

## Open Questions

- Exigir `ExpectBatteryRecalibration=true` ou evitar a ação crítica de outra forma?
