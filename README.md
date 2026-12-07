# HowToFastQA

Record a QA walkthrough on GNOME, capture evidence from DisplayPort, and generate a Markdown report with audio, screenshots, and findings. The panel indicator shows when recording is active and which finding you are describing.

## Requirements

- Ubuntu on x86-64 with GNOME running on X11 and the Ubuntu AppIndicators extension enabled.
- Python 3, GTK 3, and Ayatana AppIndicator. The Ubuntu packages are `python3-gi`, `gir1.2-gtk-3.0`, and `gir1.2-ayatanaappindicator3-0.1`.
- PipeWire, Flameshot, and XRandR for audio capture and screenshots. Active-window capture also uses `xprop` and `xwininfo` from `x11-utils`. The initial model download uses `curl`.

## Install and configure

```bash
/usr/bin/python3 install.py
/usr/bin/python3 install.py --prepare-model
~/.local/bin/howtofastqa
```

The installer adds HowToFastQA to the application menu and starts the panel indicator at login. The model setup downloads about 600 MB once. After setup, transcription runs locally with no API key or internet connection.

To update an existing installation, pause the recording, let transcription finish, and close the indicator with **Sair** (Quit). Run `/usr/bin/python3 install.py` again and open HowToFastQA from the application menu.

Open **Configurar** (Settings) from the panel indicator to select a microphone and configure keyboard shortcuts. The shortcut editor previews the keys as you press them. Click **Salvar** (Save) to confirm. If the system's audio effects cut off your voice, try selecting the microphone's direct input.

To set the suggested shortcuts during installation, run `/usr/bin/python3 install.py --configure-defaults`. The defaults are **Ctrl+Alt+Shift+A** to start or pause recording and **Ctrl+Alt+Shift+P** to capture a screenshot. Existing HowToFastQA shortcuts are kept.

## Record a QA session

1. Enter a session name and click **Nova sessão** (New session).
2. Click **Gravar** (Record) and wait for **Gravando** (Recording). The **Tempo de gravação** (Recording time) display shows the current block's elapsed time in `HH:MM:SS`.
3. While recording, click **Tirar print** (Take screenshot) beside the recording controls or use the shortcut to capture a PNG from the DisplayPort monitor. If the app window overlaps that monitor, it briefly becomes transparent. The report records the screenshot's time within the audio block.
4. Click **Pausar** (Pause) to close the WAV file and start transcription. The timer shows the duration of the saved block. Click **Gravar** again to start a new block and reset the timer.

Each session has its own folder under `${XDG_DATA_HOME:-~/.local/share}/howtofastqa/sessions`. Use **Abrir pasta da sessão** (Open session folder) to find its WAV files, screenshots, and report.

## Capture screenshots

HowToFastQA uses the active DisplayPort monitor for all screenshots. With multiple active DisplayPort monitors, set the QA monitor as primary in GNOME. If no DisplayPort monitor is active, the app shows an error and cancels the capture.

- **Tirar print** (Take screenshot) captures the whole monitor.
- **Selecionar região** (Select region) lets you crop a screenshot of the monitor.
- **Capturar janela ativa** (Capture active window) captures the part of the focused window visible on DisplayPort. Move the target window onto DisplayPort before using the shortcut.

Region and window captures open a preview where you can drag opaque masks over sensitive areas before saving.

## Record QA results

Open **Roteiro, ambiente e achados** (Checklist, environment, and findings) to enter the session environment or import numbered steps from the **Homologação do usuário** section of a Markdown file. Select the current step and mark **PASS** or **FALHOU** (Failed). Screenshots are linked to the step selected when you trigger the capture. You can also link an existing print.

### Describe a finding

1. While recording, click **Marcar achado** (Mark finding) or use its configured shortcut. The GNOME indicator turns amber and shows the finding number.
2. Describe the finding aloud. The recorder keeps writing to the same WAV.
3. Click **Encerrar achado** (End finding) or press the same shortcut again to return to normal narration. Pausing the recording also closes any active finding.

The Markdown lists the audio interval and the transcribed description under the finding. Use **Revisar achados** (Review findings) to record the expected behavior, the observed result, and the screenshot that supports it.

## Transcription and glossary

HowToFastQA uses Qwen3-ASR 0.6B with automatic language detection and two CPU threads during transcription. The timeline uses the approximate positions of speech segments in the original WAV.

Open **Glossário da transcrição** (Transcription glossary) to enter terms or use **Importar arquivo .md** (Import Markdown file). Separate terms with semicolons or put one term per line. For example:

```text
PPPoE; FastTrack; VLAN; Device Settings
```

Click **Salvar** to keep the list. If you edit the Markdown file later, import it again to update the glossary. The glossary standardizes spellings already present in the transcript, such as `fast track` to `FastTrack`.

Use **Revisar termos** (Review terms) to add candidate replacements such as `internet => InfraNet`, one per line. Compare each suggestion with the original text before approving it. Confirmed edits affect the report and can be undone.

The progress bar shows an estimated percentage based on the position of the last completed speech segment in the WAV. If you resume recording during transcription, the app stops processing and retries the pending block the next time you pause. Transcription failures appear in the app and in the Markdown. Use **Tentar transcrição pendente** (Retry pending transcription) after a failure or **Retranscrever bloco** (Retranscribe block) to process an existing WAV again.

## Markdown report

The app updates `evidencias.md` as it transcribes blocks. **Abrir Markdown** (Open Markdown) opens the report. **Copiar Markdown** (Copy Markdown) copies the report with the absolute session folder at the top. The report contains relative links to screenshots and audio, with absolute timestamps when a clock reference is available. Older block timestamps are marked as approximate. Attach the PNGs separately when the recipient cannot access the session folder.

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
- [Fictional acceptance scenario](docs/homologacao-ficticia.md)
