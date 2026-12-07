# S03 · Relatório e contexto da sessão

## Resultado

Caminho da sessão, horários verificáveis e ambiente de teste no Markdown.

## Escopo e engenharia

### Caminho e horários

- Acrescentar o caminho absoluto da sessão ao texto de **Copiar Markdown**, próximo ao título. Preservar os links relativos. O caminho identifica a pasta de origem e exige acesso ao mesmo sistema de arquivos.
- Recuperar `created_at` ao carregar a sessão. Exibir a criação da sessão e o início de cada bloco como instantes distintos, com data e fuso.
- Nos blocos novos, persistir uma referência de relógio de parede junto com o início relativo estimado do WAV. Calcular os horários absolutos com essa referência e os offsets monotônicos, incluindo os de fala e print.
- Em blocos antigos, usar `block_started.at` como aproximação quando válido. Sem referência, exibir o horário relativo. Preservar WAVs, PNGs e eventos existentes.
- Reaproveitar `session.py` para metadados, `app.py` para coletar a referência e `report.py` para renderizar arquivo e cópia. O horário de gravação do PNG pode ser posterior ao clique da captura.

### Ambiente da sessão

- Adicionar **Ambiente da sessão** com campos opcionais para produto e versão, componente e commit, ambiente, máquina ou papel da máquina, conta de teste ou papel, e túnel em **Ativo**, **Inativo** ou **Não informado**.
- Sugerir os últimos valores ao criar nova sessão. Salvar uma cópia própria em `sessao.json` e permitir corrigir os campos da sessão explicitamente. Preservar título, criação e dados existentes.
- Renderizar campos preenchidos no relatório e no Markdown copiado. Tratar valores ausentes e caracteres Markdown. Usar um rótulo da conta, sem recolher credenciais. O estado do túnel é informado pelo usuário.

## Aceite

### Caminho e horários

- [ ] Copiar uma sessão entre duas com títulos iguais e localizar o PNG pelo caminho do relatório. Mover uma cópia da pasta e conferir seus links relativos.
- [ ] Verificar dois blocos, inclusive um que cruza a meia-noite. Falas e prints mantêm ordem, offset e data com fuso.
- [ ] Simular mudança no relógio de parede durante o bloco e conferir que offsets e ordem permanecem estáveis.
- [ ] Abrir uma sessão antiga com e sem data válida. Exibir aproximação quando houver referência e omitir o absoluto quando faltar.
- [ ] Registrar uma correlação verificável com uma entrada de log e a precisão observada.

### Ambiente da sessão

- [ ] Preencher e reabrir sessão com exemplos de InfraNet, Atlas, conta de teste e túnel. O relatório reproduz os valores escolhidos.
- [ ] Criar uma segunda sessão reaproveitando o contexto, alterar commit e túnel e confirmar que a primeira sessão manteve os dados originais.
- [ ] Abrir sessão antiga, exportar campos vazios e conferir o estado de túnel não informado e o tratamento de caracteres Markdown.

## Dependências

Independente. Fornece a referência de tempo e o contexto usados pelo relatório da S05.
