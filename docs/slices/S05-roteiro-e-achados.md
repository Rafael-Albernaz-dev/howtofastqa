# S05 · Roteiro de homologação e achados

## Resultado

O relatório liga passos, resultados e achados ao áudio e às evidências capturadas.

## Escopo e engenharia

### Roteiro e resultado por passo

- Importar do Markdown a lista numerada da seção **Homologação do usuário**. Revisar dois ou três roteiros representativos antes de fechar o parser. Mostrar prévia para o usuário confirmar os passos. Tratar o arquivo como texto e persistir uma cópia na sessão com ordem e identificadores estáveis.
- Iniciar cada passo em **PENDENTE**. Permitir selecionar o passo atual e marcar **PASS** ou **FALHOU**. Guardar as marcações em eventos com horário e bloco quando houver. Permitir corrigir um resultado e reabrir a sessão com o último estado persistido.
- Vincular o print ao passo ativo no início da captura, confirmando a associação somente quando houver PNG válido. Permitir vincular um print já salvo. Mostrar o resultado mesmo quando faltar evidência.
- Exportar texto, status, horário e links por passo. Uma marcação fora da gravação pode ter data e hora, sem offset de áudio.

### Atalho e revisão de achados

- Adicionar **Marcar achado** como ação e atalho GNOME configurável. Durante a gravação, persistir o identificador do achado, bloco, offset e passo ativo quando existir. Confirmar a marcação sem abrir janela de edição nem roubar o foco. Sem gravação ativa, indicar como registrar um achado ligado ao áudio.
- Permitir revisar **Esperado**, **Observado** e a evidência escolhida. Sugerir o print mais próximo do mesmo bloco e mostrar a diferença de tempo. O usuário confirma a associação.
- Exportar no fim do relatório os achados com horário, passo quando houver, detalhes e links confirmados. Preservar achados incompletos como itens a completar.

## Aceite

### Roteiro e resultado por passo

- [ ] Importar Markdown com texto antes e depois da seção e itens multilinha. Conferir na prévia a lista de passos reconhecidos.
- [ ] Cancelar ou importar arquivo sem a seção ou sem passos válidos. Preservar o roteiro anterior e exibir orientação quando houver erro.
- [ ] Marcar um passo **PASS** e outro **FALHOU**, capturar print e reabrir. Conferir passo, horário, status e evidência no relatório.
- [ ] Trocar o passo ativo enquanto um print é processado. A evidência mantém o passo ativo no início da captura.
- [ ] Corrigir um resultado e exportar outra sessão sem roteiro. Conferir a persistência e a compatibilidade.

### Atalho e revisão de achados

- [ ] Marcar um achado enquanto outro app está em foco e confirmar continuidade da gravação, foco e offset do bloco.
- [ ] Marcar achados com e sem passo ativo e reabrir a sessão. Ambos continuam disponíveis para revisão.
- [ ] Usar prints em dois blocos. Sugerir o mais próximo do bloco correto e só publicar o link definitivo após confirmar.
- [ ] Preencher os detalhes e conferir a seção final no Markdown, inclusive quando não houver prints.

## Dependências

Depende da S03 para horários e relatório. Validar primeiro os passos e depois os achados. A slice pode usar os prints de monitor existentes enquanto a S04 está em desenvolvimento.
