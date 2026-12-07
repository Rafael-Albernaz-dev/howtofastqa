# S06 · Revisão de vocabulário técnico

## Resultado

O glossário corrige grafias reconhecidas e ajuda a revisar confusões como `internet` e `InfraNet`, sem atribuir ao áudio termos da lista que não foram falados.

## Escopo e engenharia

### Glossário e revisão

- Preservar Qwen3-ASR local, importação de `.md` e normalização determinística de grafias equivalentes.
- Oferecer correções sugeridas para variantes conhecidas do projeto ou da sessão. O usuário confirma o trecho quando a grafia reconhecida também é uma palavra legítima, como `internet`.
- Comparar o original com o texto revisado usando a mesma gravação e preservar offsets e evidências. Manter a transcrição original disponível e distinguir sugestão de alteração confirmada.
- Medir termos exatos, frases mistas, omissões e tempo. Omissões sem aproximação reconhecível devem aparecer como limite observado do modelo. Mudança de modelo ou de prompt pode ser investigada em separado.

## Aceite

### Glossário e revisão

- [ ] Comparar uma fala sobre `InfraNet` e outra sobre `internet`. Confirmar a sugestão apenas no trecho correto.
- [ ] Transcrever um áudio com só um termo de um glossário maior. Confirmar que os demais termos não foram acrescentados.
- [ ] Conferir **PPPoE**, **Atlas**, **Platform**, **Coletor** e uma frase em inglês com números. Registrar termos corretos, sugestões, correções e omissões.
- [ ] Comparar exportações antes e depois, verificar horários e links e conferir que o processo continua local.

## Dependências

Independente. Validar com uma amostra própria, incluindo termos técnicos e frases misturadas em português e inglês.
