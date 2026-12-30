# Tasks

A implementação e os testes de cancelamento e de falha foram concluídos em `smart-battery-care` (tarefas 4.1 a 4.7).

## 1. Ação crítica do UPower

- [ ] 1.1 Decidir com o usuário entre exigir `ExpectBatteryRecalibration=true`, que muda `/etc`, e outra forma de evitar a suspensão em 2%; registrar a decisão em `design.md`
- [ ] 1.2 Implementar a decisão, detectando a condição antes de oferecer o início; verificar com testes e `bash scripts/check.sh`

## 2. Teste e liberação

- [ ] 2.1 Com autorização do usuário e trabalho salvo, executar uma calibração completa; aprovar se o TLP sair com 0, o journal não mostrar suspensão nem desligamento, `charge_behaviour` estiver em `[auto]`, a carga chegar a 100% e o limite for restaurado
- [ ] 2.2 Se 2.1 aprovar, mudar `calibrationReleased` para verdadeira e conferir a seção no painel com teclado; se reprovar, mantê-la falsa e registrar o desfecho em `design.md`
- [ ] 2.3 Se liberada, documentar requisitos, duração, riscos e cancelamento no `README.md` e `DESIGN.md`, sem prometer correção da capacidade; verificar com `bash scripts/check.sh`
