# HowToFastQA

Record a QA walkthrough on GNOME, capture screenshots, and generate a Markdown report with audio and categorized findings. The panel indicator shows when recording is active, its total duration, and the current finding category.

## Requirements

- Ubuntu on x86-64 with GNOME running on X11 and the Ubuntu AppIndicators extension enabled.
- Python 3, GTK 3, and Ayatana AppIndicator. The Ubuntu packages are `python3-gi`, `gir1.2-gtk-3.0`, and `gir1.2-ayatanaappindicator3-0.1`.
- PipeWire for audio recording. Monitor and window captures use Flameshot and XRandR. Active-window capture also uses `xprop` and `xwininfo` from `x11-utils`.
- The `gnome-screenshot` package provides the GNOME area selector. The initial model download uses `curl`.

## Install and configure

Install the GNOME area selector on Ubuntu if you use **Selecionar região**, including when upgrading an existing installation.

```bash
sudo apt install gnome-screenshot
```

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

Click the HowToFastQA icon in the GNOME top bar to open the recording, finding, and screenshot controls. Use **Configurar** to open the main window and create or reopen a named session.

1. Enter a session name and click **Nova sessão** (New session).
2. Click **Gravar** (Record) and wait for **Gravando** (Recording). **Gravação total** (Total recording time) includes all audio blocks in the session and appears in the indicator while recording. The main window also shows the current block's time.
3. While recording, click **Tirar print** (Take screenshot) beside the recording controls or use the shortcut to capture a PNG from the DisplayPort monitor. If the app window overlaps that monitor, it briefly becomes transparent. The report records the screenshot's time within the audio block.
4. Click **Pausar** (Pause) to close the WAV file and start transcription. Click **Gravar** again to start a new block and keep accumulating time in the same session.

Each session has its own folder under `${XDG_DATA_HOME:-~/.local/share}/howtofastqa/sessions`. Use **Abrir pasta da sessão** (Open session folder) to find its WAV files, screenshots, and report.

## Capture screenshots

- **Tirar print** (Take screenshot) captures the whole DisplayPort monitor.
- **Selecionar região** (Select region) opens the GNOME area selector. Drag across the area you want to capture on the desired monitor.
- **Capturar janela ativa** (Capture active window) captures the part of the focused window visible on DisplayPort. Move the target window onto DisplayPort before using the shortcut.

For monitor and window captures, set the QA monitor as primary in GNOME if several DisplayPort monitors are active. The app shows an error for these captures when no DisplayPort monitor is active.

Region and window captures open a preview where you can drag opaque masks over sensitive areas before saving. Cancel the selection or the preview to discard the screenshot.

## Record QA results

Open **Roteiro, ambiente e achados** (Checklist, environment, and findings) to enter the session environment or import numbered steps from the **Homologação do usuário** section of a Markdown file. Select the current step and mark **PASS** or **FALHOU** (Failed). Screenshots are linked to the step selected when you trigger the capture. You can also link an existing print.

### Describe a finding

1. While recording, click **Bug**, **Ajuste** (Adjustment), or **Feature** in the GNOME indicator menu or the main window. The active category is highlighted and the panel shows how long the current finding has been active. The menu shows the accumulated time for each category.
2. Describe the finding aloud. The recorder keeps writing to the same WAV.
3. Click the active category again to return to normal narration, or click another category to start a new finding. Pausing closes the active finding.

The **Marcar achado** (Mark finding) shortcut starts a Bug or closes the active finding. The Markdown groups findings by category and lists each audio interval and transcribed description. Older findings appear under **Sem categoria** (Uncategorized). Use **Revisar achados** (Review findings) to record what you expected, what you observed, and the supporting screenshot.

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
