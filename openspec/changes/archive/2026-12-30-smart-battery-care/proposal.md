# Proposal

## Why

O gráfico de uso perde quase todo o começo das sessões longas: numa sessão real de 8h11, não restou nenhuma leitura entre 0 min e 4h19. O histórico também mistura baterias físicas diferentes sob o nome `BAT0`. Além disso, o plugin substitui o painel do Omarchy sem oferecer o controle do limite de carga que o painel 4.6 já tem, e falta um diagnóstico compreensível.

## What Changes

- Manter as amostras distribuídas por toda a sessão e desenhar o gráfico em intervalos iguais de tempo.
- Registrar o consumo durante a suspensão e indicá-lo no gráfico, em vez de mostrar uma queda sem explicação.
- Mostrar o consumo médio da sessão em % por hora, sem contar a suspensão.
- Separar sessões e médias por bateria física.
- **BREAKING** (dados locais): o `usage.json` atual não identifica a bateria. Ele permanece intocado, e o histórico novo começa vazio em outro arquivo.
- Mostrar e controlar o limite de carga: ligar, desligar e carregar até 100% uma vez.
- Adicionar um modo automático opcional, que escolhe entre limitar e liberar 100% e informa o motivo.
- Deixar a calibração assistida implementada, mas oculta: ela reprovou no teste real e continua na change `battery-calibration`.
- Adicionar o diagnóstico somente leitura, com prévia do texto e envio ao agente de IA padrão do Omarchy.
- Atualizar o README: a promessa "sem rede" passa a ter a exceção do envio confirmado ao agente.

## Capabilities

### New Capabilities

- `battery-usage-history`: medição das sessões na bateria, separação por bateria física, consumo em suspensão, médias e gráfico.
- `charge-limit`: exibição e controle do limite de carga, incluindo o modo automático.
- `battery-diagnosis`: relatório de saúde somente leitura e envio confirmado ao agente padrão.

### Modified Capabilities

Nenhuma. O projeto ainda não tem specs no OpenSpec.

## Impact

- **Código**: `usage.py`, `battery.py`, `UsageModel.js`, `UsageChart.qml`, `Panel.qml`, `Model.js`, catálogos `i18n/`, testes e `scripts/check.sh`. Novos módulos para limite, calibração e diagnóstico.
- **Dados locais**: novo formato em `~/.local/state/omarchy-battery/`.
- **Dependências**: `omarchy-battery-limit` (Omarchy 4.6) para o limite. É opcional; sem ela, a seção fica oculta.
- **Privilégios**: nenhuma função visível pede senha.
- **Privacidade**: o relatório só sai da máquina depois da confirmação, pelo agente escolhido no Omarchy.
- **Documentação**: `README.md`, `DESIGN.md` e `manifest.json`.
