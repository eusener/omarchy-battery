---
change: smart-battery-care
created: 2026-12-29
depends_on: []
---

# Intent: Cuidado inteligente da bateria

## Pedido original

> ajuste o plugin para corrigir o grafico de consumo x tempo de uso e verifique tambem a questao do threshold da bateria , esta travado em 80% gostaria do plugin controlar isso de forma inteligente, adicione tambem a funcionalidade de calibrar a bateria e rodar um diagnostico completo com IA pegando o resultado e enviando para um agente explicar  use a skill openspec-propose para criar a change e debata comigo sobre as duvidas para clarificar

Respostas às dúvidas (2026-12-29):

> 1 esta no tlp.conf, 2 ocorreu a troca mas a bateria nova não era original então retornei a original, 3 aceito sua proposta, 4 positivo aceito, 5 abra no agente default hoje é o claude, 6 aceito pode iniciar o openspec

Propostas aceitas nos itens 3 a 6:

- 3: limitar a 80% quando o notebook fica muito tempo na tomada, liberar 100% quando o uso recente pede e ter um botão manual, sem senha.
- 4: calibrar com o `recalibrate` do TLP, com confirmação, progresso e cancelamento.
- 5: usar o agente padrão do Omarchy, remover o número de série e mostrar o que será enviado.
- 6: diagnóstico somente leitura, sem teste de carga.

Confirmação posterior (2026-12-29):

> aceito os dois

Refere-se ao modo automático começar desligado e aos valores de 24 h e 60 pontos percentuais.

Esclarecimento do gráfico (2026-12-29), escolhido entre quatro opções:

> Carga + ritmo médio: mantém o percentual restante por tempo e acrescenta um número com o consumo médio da sessão em % por hora, sem contar a suspensão.

## Problema

O gráfico perde o começo das sessões longas, o histórico mistura baterias físicas diferentes, e o plugin substitui o painel original do Omarchy sem oferecer o controle do limite de carga. Também não há como calibrar a bateria nem entender o que as leituras significam.

## Objetivo

Confiar no que o painel mostra e deixar o plugin cuidar do limite, da calibração e da explicação da saúde da bateria.

## Fora de escopo

- Limites diferentes do par oferecido pelo hardware via UPower (75–80% neste notebook).
- Gráfico de potência em watts.
- Teste de carga ou estresse no diagnóstico.
- Recuperar amostras já descartadas.
- Editar `/etc/tlp.conf`, ativar o `tlp.service` ou trocar o agente padrão do usuário.
- Calibração agendada ou iniciada sem confirmação.

## Critérios de sucesso

- Uma sessão de 8 h aparece no gráfico sem buraco no começo, com o consumo médio em % por hora.
- Trocar de bateria não mistura sessões nem médias.
- O painel mostra o limite real, permite mudá-lo e explica a decisão automática.
- A calibração começa após confirmação, mostra progresso e pode ser cancelada sem deixar a bateria em descarga forçada.
- O diagnóstico abre no agente padrão com exatamente o texto mostrado antes do envio, sem número de série.

## Premissas e restrições

- O modo automático do limite começa desligado: o plugin é público e não deve mudar o carregamento de ninguém sem um clique.
- "Muito tempo na tomada" são 24 h de alimentação externa sem uso na bateria no meio; suspensão na tomada conta, computador desligado não conta nem zera; "o uso pede 100%" são pelo menos 2 das últimas 5 sessões gastando mais de 60 pontos percentuais.
- Marcar suspensões no gráfico e tirar da média sessões dominadas por elas faz parte da correção: os dados reais mostram quedas e médias que não vêm do uso.
- A calibração só fica visível depois de aprovada em um teste real. O teste completo reprovou em 2026-12-29, e ela passou para a change `battery-calibration`; o critério de sucesso correspondente vale lá.
- Em 2026-12-29 as linhas de limite do `tlp.conf` estavam comentadas, o `tlp.service` desativado e o kernel informava 0/100. O limite de 80% não estava ativo.
- Em 2026-12-29 o agente padrão registrado no Omarchy era `qwen`, não `claude`. O plugin segue o que estiver configurado.
