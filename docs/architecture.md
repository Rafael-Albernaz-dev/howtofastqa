# Arquitetura

A versão inicial atende Ubuntu GNOME em X11. O painel superior usa um indicador Ayatana, a janela usa GTK3 e o GNOME registra dois atalhos próprios via GSettings. `Gtk.Application` encaminha os comandos de uma segunda invocação para a instância primária via D-Bus. A entrada XDG inicia o indicador depois do login.

O processo primário administra uma sessão de QA e no máximo uma gravação e uma captura em andamento. PipeWire grava áudio PCM mono a 16 kHz. Flameshot captura sob demanda o retângulo do monitor consultado via XRandR. O código recebe o PNG, salva no diretório da sessão e registra o identificador do bloco e o tempo monotônico relativo ao início estimado do áudio. Esta estimativa é obtida pela chegada das primeiras amostras no WAV. Mudanças no relógio de parede não alteram a posição relativa do print.

```mermaid
flowchart LR
  GNOME["Painel e atalhos GNOME"] --> App["GTK3 e Ayatana"]
  App --> PW["pw-record"]
  App --> Shot["Flameshot"]
  PW --> Files["Sessão local"]
  Shot --> Files
  App --> Files
  Files --> Qwen["Qwen3-ASR local nas pausas"]
  Qwen --> Report["Markdown com evidências"]
```

Cada sessão tem `sessao.json`, `eventos.jsonl`, `audio/` e `evidencias/`. Os eventos incluem início e fim de bloco e confirmação de captura. Blocos interrompidos ficam incompletos. A escrita de cada PNG e dos arquivos derivados usa um arquivo temporário no mesmo diretório. O registro só vincula o PNG depois que ele foi publicado.

A transcrição usa o Qwen3-ASR 0.6B com detecção de idioma. Ao pausar, o controle fecha o WAV, aguarda o print em andamento e transcreve os blocos pendentes em outro processo. O speech.cpp executa o reconhecimento em CPU e usa o Silero VAD para detectar a posição dos trechos no WAV original. Após o reconhecimento, o glossário opcional normaliza grafias que correspondem a trechos do texto. Cada resultado atualiza o Markdown. Uma nova gravação interrompe o processo e mantém os WAVs pendentes para a próxima pausa. Os arquivos da sessão e os modelos ficam fora da árvore Git.

Referências [GNOME Settings Daemon](https://github.com/GNOME/gnome-settings-daemon), [Flameshot](https://github.com/flameshot-org/flameshot), [Qwen3-ASR](https://github.com/QwenLM/Qwen3-ASR), [speech.cpp](https://github.com/nyosegawa/speech.cpp) e [XDG Autostart](https://specifications.freedesktop.org/autostart/latest/).
