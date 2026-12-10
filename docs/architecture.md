# Arquitetura

O app atende Ubuntu GNOME em X11. O painel superior usa um indicador Ayatana, a janela usa GTK3 e o GNOME registra atalhos próprios via GSettings. `Gtk.Application` encaminha os comandos de uma segunda invocação para a instância primária via D-Bus. A entrada XDG inicia o indicador depois do login.

O processo primário administra uma sessão de QA e no máximo uma gravação e uma captura em andamento. PipeWire grava áudio PCM mono a 16 kHz. O XRandR identifica o DisplayPort ativo e o Flameshot captura seu retângulo ou a parte da janela ativa visível nele. Para capturar regiões, `gnome-screenshot` abre o seletor de área do GNOME e grava o PNG em um diretório temporário privado. Região e janela passam por uma revisão que pode aplicar máscaras opacas em memória antes de salvar o PNG na sessão. O cancelamento da seleção ou da revisão descarta a captura. O instante de captura é relativo ao início estimado do áudio. Uma referência de relógio de parede coletada junto com o início permite renderizar horários absolutos sem depender do relógio no momento do print.

```mermaid
flowchart LR
  GNOME["Painel e atalhos GNOME"] --> App["GTK3 e Ayatana"]
  App --> PW["pw-record"]
  App --> Shot["Flameshot / GNOME Screenshot"]
  PW --> Files["Sessão local"]
  Shot --> Files
  App --> Files
  Files --> Qwen["Qwen3-ASR local nas pausas"]
  Qwen --> Report["Markdown com evidências"]
```

Cada sessão tem `sessao.json`, `eventos.jsonl`, `audio/` e `evidencias/`. Os metadados podem conter ambiente, roteiro importado e variantes de vocabulário. Os eventos registram referências de tempo, capturas confirmadas, mudanças de resultado dos passos, achados e correções da transcrição. Blocos interrompidos ficam incompletos. A escrita de cada PNG e dos arquivos derivados usa um arquivo temporário no mesmo diretório. O registro só vincula o PNG depois que ele foi publicado.

A transcrição usa o Qwen3-ASR 0.6B com detecção de idioma. Ao pausar, o controle fecha o WAV, aguarda o print em andamento e transcreve os blocos pendentes em outro processo. O speech.cpp executa o reconhecimento em CPU e usa o Silero VAD para detectar a posição dos trechos no WAV original. Após o reconhecimento, o glossário opcional normaliza grafias que correspondem a trechos do texto. Cada resultado atualiza o Markdown. Uma nova gravação interrompe o processo e mantém os WAVs pendentes para a próxima pausa. Os arquivos da sessão e os modelos ficam fora da árvore Git.

Os botões Bug, Ajuste e Feature marcam os intervalos de descrição dentro do bloco em gravação. Trocar de categoria encerra o intervalo anterior e abre outro no mesmo ponto do áudio. O tempo total soma os blocos da sessão e o menu soma os intervalos de cada categoria, incluindo o trecho em gravação. A transcrição trata os intervalos de descrição e de narração normal separadamente e preserva suas posições no WAV. O Markdown agrupa as descrições por categoria e preserva os achados antigos em **Sem categoria**.

Referências [GNOME Settings Daemon](https://github.com/GNOME/gnome-settings-daemon), [Flameshot](https://github.com/flameshot-org/flameshot), [Qwen3-ASR](https://github.com/QwenLM/Qwen3-ASR), [speech.cpp](https://github.com/nyosegawa/speech.cpp) e [XDG Autostart](https://specifications.freedesktop.org/autostart/latest/).
