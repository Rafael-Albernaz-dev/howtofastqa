# HowToFastQA

Utilitário para narrar uma homologação e registrar evidências no GNOME. O painel indica o estado do microfone. Dois atalhos permitem iniciar ou parar um bloco de áudio e salvar um print sem trocar de janela.

## Ambiente

Ubuntu com GNOME em X11, extensão Ubuntu AppIndicators, GTK 3 e Ayatana para Python, PipeWire, Flameshot e XRandR. No Ubuntu, os pacotes de interface são `python3-gi`, `gir1.2-gtk-3.0` e `gir1.2-ayatanaappindicator3-0.1`. A preparação do modelo usa também `python3-venv`.

## Instalação e uso

```bash
/usr/bin/python3 install.py
~/.local/bin/howtofastqa
```

O instalador cria a entrada de aplicativo e inicia o indicador ocioso nos próximos logins. Abra **Configurar** no painel, selecione o monitor e o microfone e defina os dois atalhos. A caixa mostra as teclas conforme você pressiona. Clique em **Salvar** para confirmar a combinação. Você pode escolher uma entrada direta do microfone caso os efeitos do sistema cortem a voz.

Crie uma sessão, clique em **Gravar** e aguarde **Gravando**. Use o segundo atalho para salvar um PNG no monitor escolhido. Clique em **Pausar** para fechar o WAV. Clique em **Gravar** novamente para continuar na mesma sessão. Cada sessão tem uma pasta própria em `${XDG_DATA_HOME:-~/.local/share}/howtofastqa/sessions`.

Para remover o app, feche o indicador e execute `/usr/bin/python3 install.py --uninstall`. As sessões são preservadas.

- [Arquitetura](docs/architecture.md)
- [Slices](docs/slices.md)
- [Roteiro de validação](docs/qa.md)

## Transcrição e relatório

Prepare o modelo uma vez antes da primeira sessão. Isso instala o motor em um ambiente Python isolado e baixa o Whisper base multilíngue.

```bash
/usr/bin/python3 install.py --prepare-model
```

Se preferir entrar com os atalhos iniciais, instale com `/usr/bin/python3 install.py --configure-defaults`. O app propõe **Ctrl+Alt+Shift+A** para áudio e **Ctrl+Alt+Shift+P** para print. Atalhos previamente definidos pelo HowToFastQA são preservados.

Ao pausar, o Whisper transcreve os blocos pendentes em português e o app atualiza o Markdown automaticamente. O processamento usa CPU em baixa prioridade. Se você retomar a gravação antes de concluir, o app interrompe o processamento e tenta o bloco pendente na próxima pausa. **Tentar transcrição pendente** permite repetir após uma falha.

**Abrir Markdown** gera `evidencias.md` com linhas do tempo e links relativos. Para editar, salve o texto final em outro arquivo na mesma pasta. Opcionalmente, forneça o Markdown e os PNGs escolhidos a um agente para redigir o relatório. A transcrição roda offline após a preparação e o app não envia os arquivos de QA.
