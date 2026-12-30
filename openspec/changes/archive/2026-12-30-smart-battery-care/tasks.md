# Tasks

Critério para `scripts/preview.sh`, que renderiza uma seção do painel fora da tela (`omarchy agent look plugin` só mostra o ícone da barra): nenhum erro de QML e, na imagem, todos os textos citados na tarefa legíveis, sem corte nem sobreposição.

## 1. Histórico e gráfico de uso

- [x] 1.1 Escrever em `tests/test_usage.py` um teste que falhe com o código atual: sessão de 8 h com leituras a cada 30 s e nenhum intervalo acima de 5 min; confirmar a falha
- [x] 1.2 Substituir `samples[::2]` pela remoção do ponto com menor intervalo vizinho; verificar que 1.1 e os testes de limite e extremos passam
- [x] 1.3 Refazer `UsageModel.bars()` com 24 intervalos iguais e intervalos vazios; verificar em `tests/test_usage_model.js` sessões longas, curtas e com lacuna
- [x] 1.4 Registrar suspensões com `CLOCK_BOOTTIME`, limitadas a 50 e validadas na leitura; verificar com testes de suspensão, ajuste de relógio e reinício
- [x] 1.5 Tratar mudança de energia durante a suspensão; verificar com testes os casos de 40% para 70% na tomada e de 40% para 90% na bateria
- [x] 1.6 Calcular consumo médio e excluir da média sessões dominadas por suspensão; verificar com testes os casos da spec, incluindo 10% por hora, 92% para 33% e consumo zero
- [x] 1.7 Adicionar `battery_id` a `battery.py`; verificar com testes série presente, ausente, falha momentânea e duas baterias, e que a série não aparece no histórico
- [x] 1.8 Indexar sessões por `battery_id` e encerrar a sessão na troca; verificar troca e retorno da bateria com testes
- [x] 1.9 Gravar em `usage-v2.json` e preservar arquivo inválido; verificar com testes que o `usage.json` fica idêntico, que o corrompido é renomeado e que falhas de gravação e renomeação retornam `storage_error`
- [x] 1.10 Atualizar `UsageChart.qml` e `Panel.qml`; verificar com `scripts/preview.sh` três estados: sessão de 8 h com barras iguais, marca e resumo de suspensão e consumo médio; histórico vazio com o aviso para desconectar o carregador; erro de armazenamento
- [x] 1.11 Atualizar `i18n/`, `README.md` e `DESIGN.md` para o histórico e o gráfico, incluindo a limitação de baterias do mesmo modelo sem número de série; verificar com `bash scripts/check.sh`

## 2. Limite de carga

- [x] 2.1 Acumular `ac_seconds` em `usage.py`; verificar com testes suspensão na tomada, reinício, lacuna de leitura, uso na bateria e queda não observada
- [x] 2.2 Criar `decide()` em `limit.py`; verificar com testes os cenários de "Regra de decisão automática" e "Sessões consideradas na regra"
- [x] 2.3 Criar `triggers()` em `limit.py`; verificar com testes os cinco momentos de decisão e que uma mudança externa é mantida entre eles
- [x] 2.4 Aplicar decisões por `omarchy-battery-limit` com trava e registro do evento; verificar com comando falso que duas instâncias agem uma vez, que `once` não é interrompido e que uma recusa mantém o estado lido
- [x] 2.5 Adicionar ao painel estado, ligar/desligar, carga única, modo automático, motivo e erro, com teclado; verificar com `scripts/preview.sh` cada estado e com um comando falso que a instalação não altera o limite e que uma ação manual encerra o automático
- [x] 2.6 Ocultar a seção sem suporte ou sem o comando; verificar com saída falsa sem os campos `limit_*`
- [x] 2.7 Conferir no notebook, com autorização do usuário, ligar, desligar e carga única; verificar que o painel coincide com `omarchy battery limit status` e que o limite volta ao desconectar o carregador
- [x] 2.8 Documentar controle, regra, versão do Omarchy e relação com `tlp.conf` no `README.md`, com textos em `i18n/`; verificar com `bash scripts/check.sh`

## 3. Diagnóstico com IA

- [x] 3.1 Criar `diagnose.py` com os campos permitidos do design e itens ausentes; verificar com testes que série, `battery_id`, usuário, computador e caminhos não aparecem e que textos do driver são limitados
- [x] 3.2 Limitar o texto a 32 KiB; verificar com teste que suspensões e depois sessões antigas são omitidas, com a contagem, e que as leituras atuais permanecem
- [x] 3.3 Detectar desligamentos abruptos nas últimas 10 inicializações; verificar com saídas gravadas do journal: normal, abrupta e sem permissão
- [x] 3.4 Montar o pedido limitado a explicar; verificar com testes português, inglês e um idioma sem catálogo
- [x] 3.5 Adicionar ao painel gerar, prévia, copiar, enviar e cancelar; verificar com um `omarchy-agent` falso que o argumento recebido é idêntico à prévia e que copiar ou cancelar não o executa
- [x] 3.6 Tratar ausência e troca do agente padrão; verificar com um `omarchy-default-agent` falso que a troca exige nova confirmação
- [x] 3.7 Com autorização do usuário, enviar um relatório real ao agente padrão; verificar que a mensagem recebida começa e termina como a prévia
- [x] 3.8 Documentar conteúdo, envio, histórico e permissões do agente e corrigir a promessa "sem rede" no `README.md`; verificar com `bash scripts/check.sh`

## 4. Calibração

- [x] 4.1 Criar `calibrate.py` com pré-condições e a tabela de transições do design; verificar com sysfs, systemd e arquivo de resultado falsos um teste por linha da tabela
- [x] 4.2 Montar início, cancelamento e recuperação via `pkexec`, validando o nome da bateria; verificar com testes os argumentos exatos e que recusar a senha não deixa registro
- [x] 4.3 Guardar e restaurar o limite em todo estado final e pausar a regra automática; verificar com testes os limites `on`, `off` e `once`, falha na restauração, shell reiniciado e decisão automática após restaurar
- [x] 4.4 Tratar a descarga forçada como tomada em `usage.py`; verificar com testes, com e sem leitura `online` do adaptador, que não surge sessão e que `ac_seconds` não zera
- [x] 4.5 Adicionar ao painel, atrás de `calibrationReleased`, confirmação, progresso com estimativa, encerramento, alerta de descarga ativa e resultado, com teclado; verificar cada estado com `scripts/preview.sh` e que nada aparece com a constante falsa
- [x] 4.6 Com autorização do usuário, descarregar por 5 min no notebook e cancelar; aprovar se `charge_behaviour` estiver em `[auto]`, a carga voltar e o limite for restaurado
- [x] 4.7 Com autorização do usuário, repetir 4.6 matando o processo principal da unidade; aprovar com os mesmos critérios
- [x] 4.9 Registrar o desfecho dos testes reais: 4.6 e 4.7 aprovaram; a calibração completa (antiga 4.8) reprovou. `calibrationReleased` continua falsa, e a capability `battery-calibration` e as tarefas 4.8 e 4.10 foram para a change de mesmo nome

## 5. Integração

- [x] 5.1 Atualizar a versão em `manifest.json` e incluir os novos arquivos em `scripts/check.sh`; verificar que o script e a CI passam
- [x] 5.2 Fazer cópia da instalação local, atualizá-la e conferir em uma sessão real; aprovar se teclado, rolagem, os dois idiomas e dois monitores funcionarem e se a versão anterior voltar a ler seu histórico
