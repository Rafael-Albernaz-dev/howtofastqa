# Slices

## 1. Coleta no GNOME

- Indicador, janela de configuração, dois atalhos globais e instalação por usuário.
- Gravação por bloco, captura do monitor escolhido e eventos com horário relativo.
- Validação de WAV e PNG e teste de instância única em uma sessão gráfica isolada.

## 2. Transcrição e relatório

- Qwen3-ASR local em processo separado, com duas threads de CPU e acionado nas pausas.
- Exportação Markdown com trechos falados, links relativos e contexto da evidência.
- Instalação local, teste ponta a ponta, medição de desempenho e publicação.

## Próximas entregas

Entregas baseadas na auditoria da revisão `3e946be`. A implementação local está disponível para validação pelo [cenário fictício Estação Órbita](homologacao-ficticia.md).

| Slice | Entrega | Dependência técnica |
|---|---|---|
| [S03](slices/S03-relatorio-e-contexto.md) | Caminho, horários absolutos e ambiente | Independente |
| [S04](slices/S04-captura-privada.md) | Região, máscara opaca e janela ativa | Independente |
| [S05](slices/S05-roteiro-e-achados.md) | Roteiro, PASS/FALHOU, prints e atalho de achado | S03 |
| [S06](slices/S06-vocabulario-tecnico.md) | Revisão do vocabulário local | Independente |

S03 e S04 são as primeiras entregas. S05 pode começar assim que S03 estiver validada e usa os prints de monitor existentes. S06 pode avançar em paralelo. Dentro de S04, validar região e máscara antes da janela ativa. Dentro de S05, validar o roteiro antes do atalho de achado.

Em todas as slices, validar a reabertura de sessões anteriores, a continuidade do fluxo de gravação e a preservação de WAVs, PNGs e links relativos. Registrar separadamente os resultados de testes isolados e da homologação no GNOME real.
