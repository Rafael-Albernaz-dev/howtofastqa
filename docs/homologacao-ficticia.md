# Homologação do HowToFastQA · Estação Órbita

O cenário reproduz uma homologação de conexão e convite usando uma página local. A falha do convite é proposital. Os textos, versões, conta e código abaixo são fictícios.

## Preparar

1. Abra o [painel fictício](qa-fixtures/painel-orbita.html) em um navegador. Se tiver dois monitores, deixe o HowToFastQA em um e o painel no outro.
2. No app, crie a sessão **Órbita · Teste de homologação**. Abra **Roteiro, ambiente e achados → Ambiente da sessão** e preencha os valores abaixo.
3. No mesmo grupo, clique em **Importar roteiro**, escolha [roteiro-orbita.md](qa-fixtures/roteiro-orbita.md) e confirme que aparecem três passos.
4. Em **Monitor, microfone e atalhos**, configure **Marcar achado** e **Capturar janela ativa** com combinações livres. Em **Glossário da transcrição**, salve `InfraNet; Atlas; Platform; Coletor; PPPoE; VLAN; Device Settings; FastTrack`.

| Campo | Valor de teste |
|---|---|
| Produto e versão | InfraNet Demo 1.0 |
| Componente e commit | Atlas · demo-a1b2c3 |
| Ambiente | Homologação local |
| Máquina ou papel | PC de QA |
| Conta ou papel de teste | Operador fictício |
| Túnel | Inativo |

## Executar

| Passo | Ação e fala sugerida | Resultado esperado |
|---|---|---|
| 1 · Conexão | Selecione o passo 1 e grave. No painel, clique em **Verificar conexão**. Diga “Abri o InfraNet, entrei em Device Settings e o PPPoE está conectado na VLAN 120. The connection is stable.” Tire um print e marque **PASS** no app. | O painel mostra conexão ativa. O print aparece no passo 1 e a linha do tempo tem horário relativo e absoluto. |
| 2 · Convite | Selecione o passo 2. No painel, clique em **Validar convite**. Diga “Esperava convite aceito. O painel mostrou convite expirado. A internet continuou funcionando.” Com o navegador em foco, use o atalho de **Marcar achado**. Use **Selecionar região** para enquadrar o resultado e o código fictício. Na revisão, arraste sobre o código até cobri-lo por completo e salve. Marque **FALHOU** e pause. | O bloco termina, a transcrição avança e o print do passo 2 contém uma máscara opaca. Nenhuma evidência extra é gerada para a imagem anterior à máscara. |
| 3 · Atualização | Selecione o passo 3 e volte a gravar. Clique em **Atualizar painel** e diga “Atlas Platform recebeu a atualização do Coletor.” Com o navegador em foco, use o atalho de **Capturar janela ativa**. Confirme o print, marque **PASS** e pause. | O print mostra a janela em foco. O passo 3 é associado ao segundo bloco e o app permanece no monitor. |

## Revisar e exportar

1. Aguarde a transcrição chegar a **100%**. Abra **Revisar achados** e preencha **Esperado** com “Convite aceito” e **Observado** com “Convite expirado”. Confira a diferença em segundos do print sugerido e selecione a evidência mascarada como confirmação.
2. Se a fala “Abri o InfraNet” sair como “Abri o internet”, abra **Revisar termos**, digite `internet => InfraNet` e clique em **Salvar variantes**. Confirme só a proposta da fala sobre o produto. Deixe “A internet continuou funcionando” intacto. Se o Qwen já acertou as duas falas, use a variante apenas para conferir que a sugestão sobre “internet” legítima fica sem aplicar.
3. Clique em **Abrir Markdown**. Confira ambiente, três passos com **PASS / FALHOU / PASS**, bloco do achado e links dos prints. Abra o PNG do passo 2 e confira a máscara ampliando a imagem.
4. Clique em **Copiar Markdown** e cole em uma nota. O texto deve ter a pasta absoluta no topo e links relativos das evidências. Compare o horário do passo 2 com `VALIDATE_INVITE` no log do painel. Considere o intervalo entre clicar, narrar e marcar o resultado.
5. Reabra a sessão. Confira que roteiro, contexto, resultado, achado e correção confirmada permanecem. Se possível, repita a seleção de região em cada monitor e cancele uma captura com Escape. A captura cancelada não deve adicionar PNG nem travar a próxima transcrição.

## O que anotar

Registre o resultado por passo, os termos que saíram errados, a diferença aproximada de horário no log e qualquer problema de máscara, monitor ou foco. Para compartilhar com outro agente, envie o Markdown copiado e anexe os PNGs se ele não tiver acesso à pasta.
