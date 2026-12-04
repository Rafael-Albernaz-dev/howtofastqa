# HowToFastQA

Utilitário para narrar uma homologação e registrar evidências no GNOME. O painel indica o estado do microfone. Dois atalhos permitem iniciar ou parar um bloco de áudio e salvar um print sem trocar de janela.

## Ambiente

Ubuntu com GNOME em X11, extensão Ubuntu AppIndicators, GTK 3 e Ayatana para Python, PipeWire, Flameshot e XRandR. No Ubuntu, os pacotes de interface são `python3-gi`, `gir1.2-gtk-3.0` e `gir1.2-ayatanaappindicator3-0.1`.

## Instalação e uso

```bash
/usr/bin/python3 install.py
~/.local/bin/howtofastqa
```

O instalador cria a entrada de aplicativo e inicia o indicador ocioso nos próximos logins. Abra **Configurar** no painel, selecione o monitor e defina os dois atalhos. O microfone padrão do Ubuntu é usado quando o campo está vazio. Para selecionar outro, indique o serial ou nome do nó obtido via `wpctl inspect ID`.

Crie uma sessão, inicie um bloco e aguarde **Gravando**. Use o segundo atalho para salvar um PNG no monitor escolhido. Encerre o bloco para finalizar o WAV. Cada sessão tem uma pasta própria em `${XDG_DATA_HOME:-~/.local/share}/howtofastqa/sessions`.

Para remover o app, feche o indicador e execute `/usr/bin/python3 install.py --uninstall`. As sessões são preservadas.

- [Arquitetura](docs/architecture.md)
- [Slices](docs/slices.md)
- [Roteiro de validação](docs/qa.md)
