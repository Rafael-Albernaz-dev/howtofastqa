# S04 · Captura por região ou janela com proteção de dados

## Resultado

Gerar evidência de uma região ou janela com edição para cobrir dados sensíveis antes de publicar o PNG.

## Escopo e engenharia

### Região e máscara opaca

- Adicionar **Selecionar região** como ação distinta de **Tirar print**. Validar a integração com o seletor da versão instalada do Flameshot no GNOME X11.
- Permitir máscara opaca antes da confirmação. Validar e publicar somente o PNG final na pasta da sessão. Registrar a evidência após a escrita atômica.
- Usar o bloco e o horário do início da captura. Registrar a origem da evidência como região. Reaproveitar esse fluxo para as outras modalidades.
- Tratar cancelamento sem criar PNG ou evento. Restaurar controles após sucesso, cancelamento ou falha. Se o usuário pausar durante a seleção, esperar a captura encerrar antes de iniciar a transcrição e manter o vínculo com o bloco original.

### Janela ativa

- Adicionar **Capturar janela ativa** com atalho configurável. Resolver o alvo no instante do acionamento, enquanto a janela de QA está em foco.
- Identificar e validar o alvo pela sessão X11. Calcular a região visível em coordenadas de tela. Reutilizar o fluxo de captura e registro de S04.
- Informar quando a janela for o próprio HowToFastQA, estiver indisponível ou não tiver geometria válida. Nesses casos, oferecer a seleção de região. Um botão precisa permitir escolher o alvo ou conservar o foco anterior de forma verificável.
- Registrar a modalidade janela. O recorte pode incluir barras, abas e sobreposições na área visível. Região e máscara continuam disponíveis nesses casos.

## Aceite

### Região e máscara opaca

- [ ] Selecionar uma região em cada monitor no GNOME X11 real. Conferir área, horário e continuidade da gravação.
- [ ] Cobrir um segredo fictício. Conferir a máscara no PNG final e verificar que nenhum original descoberto foi salvo na pasta da sessão.
- [ ] Cancelar com Escape. Simular falha de captura e verificar que o usuário pode tentar de novo.
- [ ] Pausar com a seleção aberta. Confirmar ou cancelar e verificar que a fila segue e que o print confirmado pertence ao bloco original.
- [ ] Repetir o print rápido de monitor e verificar que o HowToFastQA continua no monitor original.

### Janela ativa

- [ ] Alternar entre janelas em monitores diferentes e confirmar o recorte, o horário, a posição do HowToFastQA e a continuidade do áudio.
- [ ] Validar janela parcialmente fora da tela, janela entre monitores e escalas ou coordenadas distintas no GNOME X11 real. O app recorta corretamente ou explica a recusa.
- [ ] Testar atalho em conflito, foco no próprio app e alvo indisponível. Preservar os atalhos existentes e evitar captura acidental de monitor inteiro.
- [ ] Conferir links e timestamps da evidência no Markdown.

## Dependências

Independente. Validar primeiro a região e a máscara. A janela ativa reutiliza o mesmo fluxo de captura e publicação. As duas modalidades exigem aceite no GNOME X11 real.
