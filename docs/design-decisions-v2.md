# Decisões de design da v2.0 (prévia)

Esta documentação descreve uma proposta em desenvolvimento na branch
`develop/v2.0-redesign`. Não representa uma versão estável ou publicada.

## Contexto e referências

A v1.1.0 organiza a fila como área principal e mantém todas as opções visíveis
em uma coluna lateral fixa. A captura de referência foi feita no aplicativo real
com a fila vazia e está em `screenshots/v1.1.0-before.png`.

Foram consultadas as páginas oficiais do [Linear Desktop](https://linear.app/docs/get-the-app)
e do [Raycast](https://www.raycast.com/) para observar a compactação do cabeçalho,
a consistência dos controles e a ênfase em ações diretas. A adaptação preserva o
fluxo offline do LocalConvert; não replica a navegação, o produto ou a identidade
visual dessas aplicações. As referências visuais mencionadas no pedido não
estavam anexadas neste contexto.

## Alternativas exploradas

O símbolo da marca segue a geometria oficial fornecida: dois chevrons
horizontais sobrepostos, sem rotação ou edição de caminho. Os arquivos
`localconvert.svg`, `localconvert-light.svg` e `localconvert-mono.svg` são as
referências. PNG e ICO são exportados desses mestres.

As duas propostas usam a identidade Transform, o mesmo conjunto de cores e uma
barra inferior persistente. Foram desenhadas para 1440×900 e apresentam somente
arquivos sintéticos:

- [Variante A — fila em primeiro plano](prototypes/v2.0/variant-a.svg): fila
  ocupa cerca de dois terços do espaço central; a saída fica em painel compacto
  à direita. Destaca importação, nomes e estados do lote.
- [Variante B — formato em primeiro plano](prototypes/v2.0/variant-b.svg):
  painel de saída mais largo, com formatos frequentes em botões explícitos; a
  fila usa linhas compactas e espaço lateral maior.

## Composição escolhida

A **variante A** é a base de implementação. A fila é a área de trabalho
frequente, e os nomes de arquivo precisam continuar legíveis em lotes mistos e
extensos. O painel de saída mantém controles contextuais sem dominar o quadro;
os formatos avançados continuam no seletor existente. A variante B foi mantida
como referência e evidencia a troca: botões de formato ficam mais visíveis, mas
reduzem a largura disponível à fila em 1366×768.

O protótipo é uma etapa de direção visual, não uma especificação rígida. A
implementação usa Qt Widgets, QSS e SVGs Lucide renderizados por Qt para manter a
compatibilidade com PySide6, Windows e Linux, sem acrescentar uma stack ou
dependência de ícones em tempo de execução.

## Princípios de implementação

- Manter a fila, seleção, descoberta de formatos, workers, cancelamento e motor
  de conversão atuais.
- Dar prioridade a um estado vazio com instrução e importação claras; em uma
  fila preenchida, compactar as linhas em vez de ampliar cada arquivo em um card.
- Manter configurações avançadas contextuais e conservar todos os avisos de
  perda/compatibilidade.
- Usar foco visível e estados de interação explícitos; validar os dois idiomas
  e os temas claro e escuro.
- Não incluir dados pessoais ou documentos da UFAL nos screenshots. Todas as
  demonstrações usam dados sintéticos.
