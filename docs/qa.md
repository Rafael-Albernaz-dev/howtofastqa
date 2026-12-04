# Roteiro de validação

1. Abra o app de homologação e faça um fluxo representativo sem o indicador. Registre tempo de resposta e percepção de fluidez.
2. Inicie o indicador. Com o app de homologação em foco, use o primeiro atalho e aguarde o estado Gravando.
3. Narre um caso, use o atalho de print e narre outro caso imediatamente depois. Encerre a coleta.
4. Confirme que o WAV contém a sua voz, que o PNG veio do monitor escolhido e que a entrada de evidência referencia o bloco correto.
5. Aguarde a transcrição automática durante a pausa. Confira os termos de negócio, a posição do print no áudio e se o link no Markdown abre o PNG.
6. Compare CPU, memória, disco e tempo de resposta do fluxo nas condições anteriores. Registre também o tempo de transcrição do bloco e se houve atraso perceptível no momento do print.
7. Após um novo login, confirme que o indicador aparece ocioso e que os atalhos ainda funcionam.

## Verificação de entrega

| Verificação | Resultado |
|---|---|
| Registro do indicador no GNOME | Confirmado no barramento da sessão X11, com a entrada de autostart validada. |
| Dois atalhos do GNOME | Entradas locais A e P registradas. O teste automatizado acionou os comandos equivalentes via D-Bus. |
| Coleta isolada | Fonte virtual PipeWire, tela Xvfb, WAV finalizado de 3,26 s e PNG apontado em 2,13 s. |
| Transcrição local | Clipe em português brasileiro de 17,76 s transcrito em 2,56 s. O processo chegou a aproximadamente 358 MiB de RSS durante esse ensaio. [Amostra de teste do FLEURS](https://huggingface.co/datasets/google/fleurs/tree/main/data/pt_br) |
| Fluxo de exportação | Janela GTK aberta em Xvfb. A ação de transcrição produziu o Markdown em 3,12 s e ordenou o PNG de 00:04 entre os trechos falados. |
| Indicador ocioso | Aproximadamente 20 MiB contabilizados no cgroup e sem novas leituras ou escritas do processo em uma amostra de 5 s. |
| Homologação real | Microfone físico, teclas com o app de QA em foco, novo login e comparação com o fluxo real ainda precisam de confirmação. |
