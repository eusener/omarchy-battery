---
change: battery-calibration
created: 2026-12-30
depends_on: [smart-battery-care]
---

# Intent: Calibração assistida da bateria

## Pedido original

Parte do pedido de `smart-battery-care`:

> adicione tambem a funcionalidade de calibrar a bateria

A intenção daquela change previa que a calibração sairia dela se o teste real reprovasse. O teste de 29/12/2026 reprovou, e o usuário mandou prosseguir com a separação.

## Objetivo

Liberar no painel uma calibração que termine sem suspender nem desligar o notebook.

## Fora de escopo

- Calibração agendada ou iniciada sem confirmação.
- Editar `/etc/tlp.conf` ou ativar o `tlp.service`.
- Prometer que a capacidade informada será corrigida.

## Critérios de sucesso

- Uma calibração completa passa no notebook sem suspensão nem desligamento.
- A função começa após confirmação, mostra progresso e pode ser cancelada sem deixar a bateria em descarga forçada.

## Premissas e restrições

- O código já está no plugin, oculto por `calibrationReleased: false`.
- Mudar `/etc/UPower/UPower.conf` e repetir o teste exigem autorização do usuário.
