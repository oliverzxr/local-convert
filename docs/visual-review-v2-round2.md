# Revisão visual v2.0 — rodada 2

Esta revisão registra a segunda rodada de homologação na branch
`develop/v2.0-redesign`. O aplicativo continua em desenvolvimento; não representa
uma versão estável ou publicada.

## Reproduções e correções

- Repeti Português → English → reabrir seletor enquanto alternava tema escuro,
  claro e aparência do sistema. A troca de idioma atualiza rótulos e opções sem
  deixar a geometria antiga do popup em cache.
- Os seletores abrem abaixo do controle quando há espaço. Quando o popup não cabe,
  ele abre acima ou é limitado à área útil da tela. O fallback também cobre
  controles temporariamente fora da tela e ambientes sem `screenAt` disponível.
- A busca pelos formatos remove opções fora do filtro sem selecionar um destino
  silenciosamente. O divisor entre formatos populares e demais opções não pode
  mais ser selecionado como se fosse um formato real.
- Escape fecha o popup; clique fora fecha o seletor; foco por teclado, navegação
  e seleção com Enter foram cobertos por regressões Qt.
- No estado vazio, os combos ficam sem seleção e desabilitados, com indicação de
  importação. A interface resume os tipos reconhecidos e aponta dependências
  opcionais. Ao importar, a matriz de compatibilidade existente determina os
  destinos disponíveis.
- O painel de qualidade usa slider e entrada numérica sincronizados. Compacto
  (70), Equilibrado (85) e Alta qualidade (95) aparecem apenas para JPEG; PNG e
  outros encoders mantêm seus parâmetros.
- O estado vazio carrega o ícone desde a primeira inicialização, e caminhos
  longos usam elipse central; o valor completo continua no tooltip e na descrição
  acessível.
- O menu Sobre abre com o tema, idioma e janela atuais e exibe a versão real.
- O progresso fica oculto quando não há conversão. Durante o trabalho ele mostra
  apenas arquivos concluídos em relação ao lote, sem estimar percentuais por
  etapa interna do codec.

## Capturas reais

As capturas abaixo foram feitas com `QMainWindow.grab()` da aplicação Qt real,
em 1366×768, usando somente duas imagens sintéticas locais. Não foram usados
arquivos pessoais ou documentos da UFAL. Os anexos citados na mensagem de
homologação não ficaram disponíveis neste checkout; as reproduções e capturas
foram produzidas novamente para esta rodada.

O script `scripts/capture_screenshots.py` gera a matriz de estados vazios, fila,
processamento, resultado, painel de detalhes rolado e Sobre nos dois temas e nos dois idiomas. Os nomes
seguem `docs/screenshots/v2.0-r2-<estado>-<tema>-<idioma>.png`.

| Estado | Escuro, PT | Escuro, EN | Claro, PT | Claro, EN |
| --- | --- | --- | --- | --- |
| Vazio | [captura](screenshots/v2.0-r2-empty-dark-pt.png) | [captura](screenshots/v2.0-r2-empty-dark-en.png) | [captura](screenshots/v2.0-r2-empty-light-pt.png) | [captura](screenshots/v2.0-r2-empty-light-en.png) |
| Fila | [captura](screenshots/v2.0-r2-queue-dark-pt.png) | [captura](screenshots/v2.0-r2-queue-dark-en.png) | [captura](screenshots/v2.0-r2-queue-light-pt.png) | [captura](screenshots/v2.0-r2-queue-light-en.png) |
| Processando | [captura](screenshots/v2.0-r2-processing-dark-pt.png) | [captura](screenshots/v2.0-r2-processing-dark-en.png) | [captura](screenshots/v2.0-r2-processing-light-pt.png) | [captura](screenshots/v2.0-r2-processing-light-en.png) |
| Resultado | [captura](screenshots/v2.0-r2-result-dark-pt.png) | [captura](screenshots/v2.0-r2-result-dark-en.png) | [captura](screenshots/v2.0-r2-result-light-pt.png) | [captura](screenshots/v2.0-r2-result-light-en.png) |
| Detalhes de saída | [captura](screenshots/v2.0-r2-details-dark-pt.png) | [captura](screenshots/v2.0-r2-details-dark-en.png) | [captura](screenshots/v2.0-r2-details-light-pt.png) | [captura](screenshots/v2.0-r2-details-light-en.png) |
| Sobre | [captura](screenshots/v2.0-r2-about-dark-pt.png) | [captura](screenshots/v2.0-r2-about-dark-en.png) | [captura](screenshots/v2.0-r2-about-light-pt.png) | [captura](screenshots/v2.0-r2-about-light-en.png) |

## Avaliação e limites

- A identidade Transform permanece sem alteração. Os símbolos Lucide estão em
  SVG no pacote, coloridos pelos tokens do tema e acompanhados dos avisos de
  licença.
- A janela preserva a composição desktop-first. A fila mantém linhas de 40 px e
  scroll vertical para lotes longos. Preferências, formatos, avisos e botões
  secundários não criam rotas de navegação ou serviços de rede.
- O painel de saída tem scroll vertical quando configurações avançadas e avisos
  excedem a altura disponível. Todos os avisos continuam acessíveis; em 1366×768
  o usuário pode rolar o painel lateral para ler a mensagem completa.
- Os testes automatizados verificam 1366×768 e uma janela menor de 980×640.
  Capturas foram renderizadas no backend Qt offscreen do Windows. Não foi possível
  homologar nesta sessão múltiplos monitores, escalas físicas de DPI distintas ou
  um gerenciador de janelas Linux.
- Não foram introduzidas dependências Python. O motor de conversão e seus
  módulos não foram alterados nesta rodada.
