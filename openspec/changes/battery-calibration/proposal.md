# Proposal

## Why

A calibração foi implementada em `smart-battery-care`, mas reprovou no teste real: com a bateria em 2%, o UPower suspendeu o notebook durante a descarga, mesmo na tomada. Por isso ela continua oculta.

## What Changes

- Decidir como evitar a ação crítica do UPower durante a calibração.
- Repetir o teste completo e, se aprovado, liberar a função no painel.
- Documentar requisitos, duração, riscos e cancelamento, sem prometer correção da capacidade.

## Capabilities

### New Capabilities

- `battery-calibration`: calibração assistida da bateria e registro do resultado.

### Modified Capabilities

Nenhuma.

## Impact

- **Código**: `calibrate.py`, `CalibrationControl.qml`, `CalibrationSection.qml` e a constante `calibrationReleased` em `Panel.qml`. O código existe e está oculto.
- **Dependências**: `tlp` e, conforme a decisão, `ExpectBatteryRecalibration` no UPower.
- **Privilégios**: iniciar, cancelar e recuperar pedem senha.
