# Histórico de versões / Changelog

## [2.0.1] — em preparação / in preparation

### Português

- A exportação de texto para PDF informa quando a fonte não pode preservar
  caracteres e encerra a conversão sem publicar um PDF alterado.
- A união de imagens em PDF contabiliza cada arquivo de entrada e soma o
  tamanho do PDF compartilhado uma vez.
- A geração de PDF aplica o limite de 500 páginas ao total, incluindo as
  páginas criadas por quebra de texto em apresentações.
- Os READMEs destacam o download, uma conversão com arquivos sintéticos,
  a origem no LAGED e os dados do benchmark publicado.

### English

- Text-to-PDF export reports characters the font cannot preserve and stops
  before publishing an altered PDF.
- Image-to-PDF merging counts each input file and includes the shared PDF size
  once.
- PDF generation enforces the 500-page limit on the full output, including
  pages created by wrapping presentation text.
- The READMEs highlight the download, a conversion using synthetic files,
  the origins at LAGED and the published benchmark data.

## [2.0.0] — 2026-12-12

### Português

- Entrega a interface v2.0 com identidade Transform, preferências refinadas,
  temas claro/escuro, idiomas PT/EN e visualizador local de licenças.
- Aperfeiçoa a aba Sobre, a fila, os seletores de formato, os estados de
  conversão, os avisos contextuais e os controles específicos de encoder.
- Preserva o motor, as rotas, os limites de segurança, os originais e o
  funcionamento offline, sem telemetria ou dependências adicionais.
- Inclui pacote portátil Windows x64 e checksum SHA-256. Consulte as notas da
  [release v2.0.0](https://github.com/oliverzxr/local-convert/releases/tag/v2.0.0).

### English

- Ships the v2.0 interface with the Transform identity, refined preferences,
  light/dark themes, Portuguese/English, and an offline license viewer.
- Refines the About tab, queue, format selectors, conversion states, contextual
  warnings, and encoder-specific controls.
- Preserves the conversion engine, routes, safety limits, originals, and
  offline operation, with no telemetry or added dependencies.
- Includes a portable Windows x64 package and SHA-256 checksum. See the
  [v2.0.0 release notes](https://github.com/oliverzxr/local-convert/releases/tag/v2.0.0).

## [2.0.0-rc.1] — candidata local para homologação / local review candidate

### Português

- Refina o tema claro com superfícies neutras mais diferenciadas, mantém a
  barra de título nativa do Windows e ajusta a composição central da aba Sobre.
- Troca o link genérico por ações com ícones para o repositório, a licença MIT
  local e as licenças de terceiros; indica visualmente a disponibilidade de
  FFmpeg/FFprobe, HEIC/HEIF e JPEG XL.
- Ajusta larguras da fila para manter a coluna de estado visível sem rolagem
  horizontal e combina os avisos de metadados, perfil de cor e georreferenciamento.
- Adiciona regressões para esses pontos. Candidata local, ainda não estável ou
  publicada; consulte o relatório de homologação RC1.

### English

- Refines the light theme with more distinct neutral surfaces, preserves the
  native Windows title bar, and centers the About composition.
- Replaces the generic link with icon buttons for the repository, local MIT
  license, and third-party licenses; adds clear status indicators for
  FFmpeg/FFprobe, HEIC/HEIF, and JPEG XL availability.
- Adjusts queue column widths to keep status visible without horizontal
  scrolling and combines metadata, color-profile, and georeferencing notices.
- Adds regression coverage for these items. This is a local candidate, not a
  stable or published release; see the RC1 review report.

## [2.0.0.dev9] — em desenvolvimento / in development

### Português

- Ajusta o tamanho das preferências ao conteúdo da seção, reduzindo o espaço
  vazio inicial; mantém detalhes de componentes opcionais acessíveis em uma
  área rolável.
- Adiciona capturas das cinco seções de preferências em português e inglês e
  nos dois temas. Esta prévia permanece local, instável e não publicada.

### English

- Fits the Preferences window to each section's content, reducing empty space
  on the initial page while keeping optional component details scrollable.
- Adds screenshots for all five Preferences sections in both languages and
  themes. This preview remains local, unstable, and unpublished.

## [2.0.0.dev8] — em desenvolvimento / in development

### Português

- Torna condicionais os avisos sobre metadados, quadros animados, perfis de cor,
  georreferenciamento e transparência, evitando afirmar perdas inexistentes em
  arquivos estáticos sem canal alfa.
- Preserva o pacote dev7 já gerado e documenta esta prévia local como dev8.

### English

- Makes metadata, animated-frame, color-profile, georeferencing, and transparency
  notices conditional so static images without alpha are not told that those
  losses definitely occurred.
- Preserves the existing dev7 bundle and records this isolated local preview as
  dev8.

## [2.0.0.dev7] — em desenvolvimento / in development

### Português

- Torna o fallback do visualizador de licenças resiliente quando um aviso
  empacotado não puder ser lido; adiciona regressão para essa condição.
- Mantém a correção e os testes da abertura repetida de Configurações. Esta
  prévia continua em desenvolvimento e não foi publicada.

### English

- Makes the license viewer's fallback resilient when a bundled notice cannot
  be read and adds regression coverage for that condition.
- Retains the Settings reopening fix and regression tests. This preview remains
  under development and is not published.

## [2.0.0.dev6] — em desenvolvimento / in development

### Português

- Corrige a abertura de Configurações: o sinal `clicked(bool)` não passa mais seu
  argumento ao seletor de seção; adiciona regressão cobrindo reaberturas, idioma,
  tema, importação, conversão e uma nova janela.
- Define Documentos/LocalConvert como destino inicial, com modos pasta da origem,
  última pasta e personalizada; cria o diretório padrão somente ao converter e
  preserva lotes originados em pastas diferentes.
- Compacta o controle de compressão PNG com níveis 0–9 e presets 1, 6 e 9,
  mantém o padrão 6, limita a altura dos controles e identifica o limite de
  redimensionamento. Inclui estado do arquivo em processamento e resumo de
  conclusão com resultados, tamanhos observados e tempo abaixo de um segundo.
- Remove a estimativa indisponível permanente, permite abrir pastas de saída
  múltiplas, apresenta licenças no aplicativo e atualiza o tema claro.
- Mantém PySide6, a matriz e os encoders existentes; não adiciona dependências,
  codecs, estimativas ou telemetria. Esta prévia não é estável nem publicada.

### English

- Fixes Settings opening: `clicked(bool)` no longer passes its argument as a
  section selector; adds regression coverage for repeated openings, language,
  theme, import, conversion, and a fresh window.
- Uses Documents/LocalConvert as the initial output folder, with source-folder,
  last-used, and custom modes; creates the default directory only when a
  conversion starts and supports batches from multiple source folders.
- Compacts PNG compression controls with levels 0–9 and 1, 6, and 9 presets,
  keeps encoder default 6, limits control height, and labels the resize limit.
  Adds the active file state and a completion summary with observed results,
  sizes, and sub-second timing.
- Removes the permanent unavailable-estimate message, supports opening multiple
  output folders, adds an in-app license viewer, and updates the light theme.
- Keeps PySide6, the existing conversion matrix and encoders; adds no dependency,
  codec, estimate, or telemetry. This preview is not stable or published.

## [2.0.0.dev5] — em desenvolvimento / in development

### Português

- Cria o popup de busca de formatos somente quando aberto, evitando instanciar
  janelas Qt flutuantes em cada seletor ocioso.
- Fecha explicitamente a janela e processa a destruição diferida no caminho de
  smoke test do executável; sincroniza o término de jobs Qt antes de liberar o
  objeto da thread.
- Mantém o motor e a matriz de conversão. Esta prévia continua sem estabilidade
  ou publicação.

### English

- Creates the format-search popup only when opened, avoiding an idle floating
  Qt window for every selector.
- Explicitly closes the window and drains deferred deletion in the executable
  smoke-test path; waits for Qt jobs to finish before releasing their thread
  object.
- Keeps the conversion engine and matrix unchanged. This preview is not stable
  or published.

## [2.0.0.dev4] — em desenvolvimento / in development

### Português

- Corrige a busca de formatos para filtrar somente o popup, preservando a opção
  confirmada, as configurações e a matriz de compatibilidade. Remove linhas
  separadoras vazias e adiciona busca por JPG/JPEG, limpeza, navegação por
  teclado e fechamento por Escape ou clique externo.
- Simplifica a fila vazia, reduz a rolagem do painel básico, diferencia as ações
  da fila e substitui o menu em cascata por preferências organizadas por seção.
- Corrige pluralização da contagem, persiste qualidade JPEG padrão e destino
  opcional, e informa tempo real decorrido e tamanhos observados após a conversão.
- Não estima tamanho de saída ou tempo restante sem dados confiáveis; não altera
  a matriz nem o motor. Esta prévia não é estável nem publicada.

### English

- Fixes format search so it filters only the popup while preserving the
  confirmed option, settings, and compatibility matrix. Removes blank separator
  rows and adds JPG/JPEG aliases, clearing, keyboard navigation, Escape, and
  outside-click dismissal.
- Simplifies the empty queue, reduces scrolling for basic output settings,
  distinguishes queue actions, and replaces the cascading menu with sectioned
  preferences.
- Fixes queue-count pluralization, persists default JPEG quality and an optional
  destination, and reports observed elapsed time and sizes after conversion.
- Does not estimate output size or remaining time without reliable data; does
  not change the compatibility matrix or conversion engine. This preview is not
  stable or published.

## [2.0.0.dev3] — em desenvolvimento / in development

### Português

- Corrige a abertura do diálogo Sobre com o tema, idioma e janela atuais.
- Adiciona regressão para validar o menu Sobre e mantém um pacote portátil
  isolado desta rodada de homologação.
- Esta prévia continua em desenvolvimento e não foi publicada.

### English

- Fixes the About dialog to use the current theme, language, and parent window.
- Adds regression coverage for the About menu and keeps this review's portable
  build isolated from earlier artifacts.
- This preview remains under development and has not been published.

## [2.0.0.dev2] — em desenvolvimento / in development

### Português

- Corrige o ícone ausente no primeiro estado vazio e ajusta os placeholders para
  caber nos seletores sem sugerir formatos antes da importação.
- Exibe caminhos de saída longos com reticências no meio, mantendo o caminho
  completo disponível no tooltip e na descrição acessível.
- Mantém o painel de avisos acessível por rolagem e acrescenta regressões para
  os problemas encontrados na homologação da rodada 2.
- Não altera a matriz nem o motor de conversão. Esta prévia não é estável nem
  publicada.

### English

- Fixes the missing icon in the initial empty state and shortens placeholders so
  they fit the selectors without implying formats before import.
- Displays long output paths with a middle ellipsis while retaining the full
  path in the tooltip and accessible description.
- Keeps output notices accessible by scrolling and adds regression coverage for
  issues found during round two review.
- Does not change the conversion matrix or engine. This preview is not stable or
  published.

## [2.0.0.dev1] — em desenvolvimento / in development

### Português

- Consolida preferências persistentes de idioma e aparência em um único menu e
  posiciona novamente os seletores ao abrir, inclusive após trocar o idioma.
- Refina a fila vazia, a barra de ações e a escolha de formatos compatíveis; o
  JPEG aparece como JPG / JPEG e mantém a extensão `.jpg`.
- Acrescenta busca e acesso aos formatos menos usados, presets de qualidade
  exclusivos para JPEG, avisos de dependências opcionais e um diálogo Sobre
  integrado à identidade Transform.
- Adota ícones SVG Lucide com avisos de licença e mantém oculto o progresso
  quando não há uma conversão em andamento.
- Preserva o motor, a matriz de formatos e as configurações específicas dos
  encoders. Esta prévia não é uma release estável ou publicada.

### English

- Consolidates persistent language and appearance preferences in one menu and
  repositions selectors every time they open, including after language changes.
- Refines the empty queue, action toolbar and compatible format selection; JPEG
  is labeled JPG / JPEG and keeps the `.jpg` extension.
- Adds search and access to less common formats, JPEG-only quality presets,
  optional dependency notices, and an About dialog aligned with Transform.
- Uses licensed Lucide SVG icons and hides progress until a conversion runs.
- Preserves the conversion engine, format matrix and encoder-specific settings.
  This preview is not a stable or published release.

## [2.0.0.dev0] — em desenvolvimento / in development

### Português

- Redesenha a área de trabalho em Qt Widgets com fila ampla, saída contextual,
  opções avançadas expansíveis e temas claro e escuro.
- Introduz a identidade Transform com geometria oficial em SVG e exportações
  PNG/ICO para a janela e o executável Windows.
- Mantém o motor de conversão, seus limites e dependências; acrescenta testes
  de interface para temas, idiomas, fila extensa, foco e opções contextuais.
- Documenta a prototipação, o sistema visual e a estratégia de builds isolados
  por versão. Esta prévia não é uma release estável ou publicada.

### English

- Redesigns the Qt Widgets workspace with a wider queue, contextual output
  settings, expandable advanced options, and light and dark themes.
- Introduces the Transform identity using the official SVG geometry and PNG/ICO
  exports for the window and Windows executable.
- Preserves the conversion engine, its limits, and dependencies; adds interface
  tests for themes, languages, long queues, focus, and contextual settings.
- Documents the prototypes, visual system, and isolated per-version build
  strategy. This preview is not a stable or published release.

## [1.1.0] — 2026-12-11

### Português

- Introduz identidade visual original em SVG, PNG e ICO e integra o ícone à
  janela e ao executável portátil Windows.
- Refina espaçamento, tipografia, hierarquia e consistência visual da interface,
  sem alterar o motor de conversão.
- Atualiza os READMEs em português e inglês, acrescenta benchmarks visuais e
  organiza a documentação de formatos, limites, segurança e build em `docs/`.
- Inclui capturas da aplicação com PDFs sintéticos e sem dados privados.

### English

- Adds an original SVG, PNG and ICO identity and integrates the icon into the
  application window and portable Windows executable.
- Refines interface spacing, typography, hierarchy and visual consistency
  without changing the conversion engine.
- Updates the Portuguese and English READMEs, adds visual benchmarks and
  organizes format, limitation, security and build documentation under `docs/`.
- Includes application screenshots using synthetic PDFs and no private data.

## [1.0.0] — 2026-11-30

Primeira versão estável. Consulte a
[release 1.0.0](https://github.com/oliverzxr/local-convert/releases/tag/v1.0.0)
para o pacote e os avisos originais.

First stable release. See the original
[1.0.0 release](https://github.com/oliverzxr/local-convert/releases/tag/v1.0.0)
for its package and notices.
