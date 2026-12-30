---
change: smart-battery-care
---

# Revisão elephant-goldfish

## Rodada 1 · 2026-12-29

- [x] **[bloqueante]** (design §6; battery-calibration) O que acontece se o carregador sair, ou o computador reiniciar ou ficar sem energia durante a calibração?
  - Elephant: o TLP detecta a falta do carregador e encerra; o `ExecStopPost` desliga a descarga forçada. Após queda de energia, a próxima execução marca como incompleta e oferece desligar a descarga, se ainda ativa. Atualizados: `design.md` §6, spec ("Encerramento seguro da descarga", "Recuperação após desligamento abrupto"), tarefas 4.1 e 4.2.
- [x] **[bloqueante]** (design §6; tasks 4.1–4.3) Como o limite é guardado e restaurado em cada caso, inclusive `once`, e o serviço do Omarchy interfere?
  - Elephant: é guardado antes do início e restaurado em todo estado final; `once` volta como ligado. O serviço só age com carga única pendente, que é removida no início. Atualizados: `design.md` §6, spec ("Limite anterior restaurado"), tarefa 4.3.
- [x] **[bloqueante]** (design §6; tasks 4.1) Como distinguir concluída, incompleta e cancelada se a unidade some, e como sair da fase de recarga?
  - Elephant: o `ExecStopPost` grava o resultado em `/run`, e há uma tabela de transições com prazo de 12 h. Atualizados: `design.md` §6, spec ("Fase de recarga"), tarefa 4.1.
- [x] **[bloqueante]** (design §5; charge-limit) As 24 h sobrevivem à suspensão, ao reinício e a lacunas de leitura?
  - Elephant: sim. A suspensão na tomada conta; o período desligado não soma nem zera; uma queda não observada acima de 2 pontos zera. Atualizados: `INTENT.md`, `design.md` §5, spec ("Contagem do tempo na tomada"), tarefa 2.1.
- [x] **[importante]** (INTENT) "Consumo x tempo de uso" é percentual por tempo ou potência?
  - Elephant: o usuário escolheu manter a carga restante e acrescentar o consumo médio em % por hora. Atualizados: `INTENT.md`, `proposal.md`, spec ("Consumo médio da sessão"), tarefas 1.6 e 1.10.
- [x] **[importante]** (charge-limit) O fim da calibração e da carga única são momentos de decisão?
  - Elephant: o fim da calibração passa a ser. O fim da carga única não é: o limite volta e vale até a próxima conexão. Atualizados: spec ("Momentos de decisão"), `design.md` §5.
- [x] **[importante]** (battery-calibration) O que é cancelar durante a recarga?
  - Elephant: encerra o acompanhamento sem senha e restaura o limite. Atualizada: spec ("Fase de recarga").
- [x] **[importante]** (tasks 4.5–4.7; design Risks) O que aprova a calibração, inclusive se o UPower agir em 2%, e o que ocorre se ela reprovar ou não for autorizada?
  - Elephant: os critérios estão nas tarefas. A função fica oculta até ser aprovada; caso contrário, a capability vai para outra change. O bloqueio de suspensão pode ser ignorado por processos privilegiados, por isso o teste é obrigatório. `recalibrate` não verifica se o `tlp.service` está ativo, segundo a leitura do código. Atualizados: `INTENT.md`, spec ("Liberação após teste real"), `design.md`, tarefas 4.5 a 4.9.
- [x] **[importante]** (design §4) Como a migração lida com vários monitores, cópia existente e retorno à versão anterior?
  - Elephant: não há mais migração. O histórico novo usa outro arquivo e o antigo fica intocado. Atualizados: `proposal.md`, `design.md` §4, spec ("Dados antigos permanecem intocados", "Falhas de armazenamento visíveis"), tarefa 1.9.
- [x] **[importante]** (design §3) O identificador é estável, e o que ocorre com campos vazios, baterias idênticas ou duas baterias?
  - Elephant: a capacidade saiu do hash, falhas momentâneas são toleradas e baterias simultâneas são separadas. Duas do mesmo modelo sem série não podem ser distinguidas, limitação que será documentada. Atualizados: `design.md` §3, spec ("Histórico separado por bateria física"), tarefa 1.7.
- [x] **[importante]** (design §7; tasks 3.1–3.2) Quais campos entram, o que é cortado, o que caracteriza um desligamento normal e como evitar instruções vindas do driver?
  - Elephant: a lista de campos, a ordem de corte e os marcadores estão escritos; textos do driver têm até 64 caracteres e nenhuma linha do journal é incluída. Atualizados: `design.md` §7, spec ("Tamanho limitado e completo", "Conteúdo de origem controlada"), tarefas 3.1 a 3.3.
- [x] **[importante]** (design §2) Como ficam mudança de energia durante a suspensão, hibernação e consumo zero ou negativo?
  - Elephant: a sessão termina na última leitura na bateria, sem consumo atribuído; a hibernação segue o mesmo caminho da suspensão, porque o kernel restaurado mantém o `boot_id`; sessão sem queda entra na média. Atualizados: `design.md` §2, spec ("Mudança de energia durante a suspensão"), tarefas 1.5 e 1.6.
- [x] **[importante]** (charge-limit) O que conta como sessão e como gasto na regra dos 60 pontos?
  - Elephant: sessões concluídas com 5 minutos ou mais, somando uso e suspensão, sem a ativa. Atualizados: spec ("Sessões consideradas na regra"), `design.md` §5.
- [x] **[importante]** (tasks 2.2–2.5) Quais tarefas verificam gatilhos, modo inicial, ação manual, recusa e carga única?
  - Elephant: foram separadas nas tarefas 2.3, 2.4, 2.5 e 2.7.
- [x] **[menor]** (tasks 3.4) O texto exato será verificado com o agente real?
  - Elephant: sim, na nova tarefa 3.7, com autorização do usuário.
- [x] **[menor]** (proposal) As suspensões no gráfico e na média foram pedidas?
  - Elephant: não literalmente. Fazem parte da correção, porque os dados reais têm quedas de 7 pontos em 46 s e uma sessão de 5 min com queda de 59 pontos. Atualizado: `INTENT.md` (premissas).
- [x] **[menor]** (tasks 3.3) Qual idioma o pedido usa fora de português e inglês?
  - Elephant: texto em inglês, pedindo resposta no idioma configurado. O terceiro catálogo é `pt`, também português. Atualizados: `design.md` §7, spec ("Pedido limitado a explicar"), tarefa 3.4.
- [x] **[menor]** (tasks 1.9 e 4.4) Onde se verificam os avisos, a estimativa e o resultado visual?
  - Elephant: nas tarefas 1.10 e 4.5, com critério de aprovação no início do `tasks.md`.

## Rodada 2 · 2026-12-29

A numeração das tarefas da calibração mudou nesta rodada: as antigas 4.4 a 4.9 passaram a 4.5 a 4.10. Na rodada 1, as perguntas citam os números antigos e as respostas, os atuais.

- [x] **[importante]** (battery-calibration "Calibração não conta como uso") Como a descarga forçada na tomada é reconhecida para não criar sessão nem zerar o tempo na tomada?
  - Elephant: `usage.py` lê a descarga forçada e trata a fonte como tomada. Atualizados: `design.md` §5, spec, nova tarefa 4.4.
- [x] **[importante]** (battery-calibration x charge-limit) No modo automático, prevalece o limite restaurado ou a decisão ao fim da calibração?
  - Elephant: restaura primeiro, avalia em seguida, e a decisão prevalece. Atualizados: `design.md` §6, spec ("Limite anterior restaurado"), tarefa 4.3.
- [x] **[importante]** (design §6) E se a descarga termina com o shell parado e o computador reinicia antes da leitura?
  - Elephant: fica incompleta. É raro e evita declarar concluído algo não observado. Atualizado: `design.md` §6.
- [x] **[importante]** (design §6) Onde está registrado que `recalibrate` funciona com o `tlp.service` desativado?
  - Elephant: agora no `design.md` §6, como conclusão da leitura do código, a confirmar na tarefa 4.6.
- [x] **[menor]** (battery-usage-history) O que é sessão parcial, e ela entra na média e na regra?
  - Elephant: é a que teve o início não observado; entra em ambas depois de concluída. Atualizados: `design.md` §2, spec ("Sessões parciais").
- [x] **[menor]** (design §2) Uma subida de até 2 pontos na suspensão entra na soma?
  - Elephant: não, conta como consumo zero. Atualizado: `design.md` §2.
- [x] **[menor]** (tasks 1.11) Qual tarefa documenta a limitação das baterias idênticas sem série?
  - Elephant: a 1.11, agora de forma explícita.
