# HowToFastQA

Record your QA walkthrough on GNOME, capture screenshots without switching windows, and generate a Markdown report that puts the transcript and screenshots on the same timeline. The GNOME panel indicator shows when the microphone is recording.

## Requirements

- Ubuntu on x86-64 with GNOME running on X11 and the Ubuntu AppIndicators extension enabled.
- Python 3, GTK 3, and Ayatana AppIndicator. The Ubuntu packages are `python3-gi`, `gir1.2-gtk-3.0`, and `gir1.2-ayatanaappindicator3-0.1`.
- PipeWire, Flameshot, and XRandR for audio capture, screenshots, and monitor selection, plus `curl` for the initial model download.

## Install and configure

```bash
/usr/bin/python3 install.py
/usr/bin/python3 install.py --prepare-model
~/.local/bin/howtofastqa
```

The installer adds HowToFastQA to the application menu and starts the panel indicator at login. The model setup downloads about 600 MB once. After setup, transcription runs locally with no API key or internet connection.

Open **Configurar** (Settings) from the panel indicator to select a monitor and microphone and set the two keyboard shortcuts. The shortcut editor previews the keys as you press them. Click **Salvar** (Save) to confirm. If the system's audio effects cut off your voice, try selecting the microphone's direct input.

To set the suggested shortcuts during installation, run `/usr/bin/python3 install.py --configure-defaults`. The defaults are **Ctrl+Alt+Shift+A** to start or pause recording and **Ctrl+Alt+Shift+P** to capture a screenshot. Existing HowToFastQA shortcuts are kept.

## Record a QA session

1. Enter a session name and click **Nova sessão** (New session).
2. Click **Gravar** (Record) and wait for **Gravando** (Recording). The **Tempo de gravação** (Recording time) display shows the current block's elapsed time in `HH:MM:SS`.
3. While recording, click **Tirar print** (Take screenshot) beside the recording controls or use the shortcut to capture a PNG from the selected monitor. If the app window overlaps that monitor, the button briefly makes it transparent while keeping it in place. The report records the screenshot's time within the audio block.
4. Click **Pausar** (Pause) to close the WAV file and start transcription. The timer shows the duration of the saved block. Click **Gravar** again to start a new block and reset the timer.

Each session has its own folder under `${XDG_DATA_HOME:-~/.local/share}/howtofastqa/sessions`. Use **Abrir pasta da sessão** (Open session folder) to find its WAV files, screenshots, and report.

## Transcription and glossary

HowToFastQA uses Qwen3-ASR 0.6B with automatic language detection and two CPU threads during transcription. The timeline uses the approximate positions of speech segments in the original WAV.

Open **Glossário da transcrição** (Transcription glossary) to enter terms or use **Importar arquivo .md** (Import Markdown file). Separate terms with semicolons or put one term per line. For example:

```text
PPPoE; FastTrack; VLAN; Device Settings
```

Click **Salvar** to keep the list. If you edit the Markdown file later, import it again to update the glossary. The glossary standardizes spellings already present in the transcript, such as `fast track` to `FastTrack`.

The progress bar shows an estimated percentage based on the position of the last completed speech segment in the WAV. If you resume recording during transcription, the app stops processing and retries the pending block the next time you pause. Transcription failures appear in the app and in the Markdown. Use **Tentar transcrição pendente** (Retry pending transcription) after a failure or **Retranscrever bloco** (Retranscribe block) to process an existing WAV again.

## Markdown report

The app updates `evidencias.md` as it transcribes blocks. **Abrir Markdown** (Open Markdown) opens the report. **Copiar Markdown** (Copy Markdown) copies the report text to the clipboard for pasting into another tool or agent. The report contains timestamped speech and relative links to screenshots and audio. Attach the PNGs separately when the recipient cannot access the session folder. Save manual edits to a separate file in the same folder so the links keep working.

## Uninstall

Close the panel indicator, then run:

```bash
/usr/bin/python3 install.py --uninstall
```

Saved sessions are kept.

## Project documentation

- [Architecture](docs/architecture.md)
- [Implementation milestones](docs/slices.md)
- [QA checklist](docs/qa.md)
