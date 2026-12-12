# Homologação visual e técnica — LocalConvert v2.0.0-rc.1

Esta é uma candidata **local para homologação**, ainda não estável nem publicada.
Foi preparada em `develop/v2.0-redesign` sobre a identidade Transform e os
componentes aprovados na dev9. A v1.1.0 e sua release permanecem intactas.

## Ajustes desta rodada

- O tema claro agora separa melhor canvas, painéis, campos e área de importação
  com neutros acinzentados e mantém o violeta. A barra de título continua nativa;
  no Windows, a aplicação solicita ao DWM a aparência correspondente ao tema.
- A aba Sobre centraliza logo, nome, versão, slogan, descrição e autoria. O
  perfil `@oliverzxr` continua ligado ao perfil pessoal; botões com iconografia
  Lucide abrem o repositório específico, a licença MIT local e o visualizador de
  licenças de terceiros.
- As colunas da fila reservam espaço para o estado e não exibem rolagem
  horizontal; nomes longos são elididos e o tooltip preserva o caminho de origem.
  O tooltip do campo de destino conserva o caminho completo.
- A altura da seção de parâmetros acompanha o controle do formato ativo; trocar
  PNG por TIFF não mantém o espaço da configuração PNG oculta.
- Os indicadores de FFmpeg/FFprobe, HEIC/HEIF e JPEG XL distinguem estados
  disponível, parcial e indisponível. Os avisos de imagem combinam metadados,
  perfis de cor e georreferenciamento em uma mensagem sem duplicação.
- O smoke test do executável exercita abertura e fechamento repetidos de
  Configurações, importação e conversão de uma imagem sintética. As preferências
  desse modo de teste ficam em um diretório temporário.

Nenhum codec ou dependência foi adicionado. O núcleo `core.py`, os adaptadores
de conversão e o benchmark são byte a byte iguais aos da tag `v1.1.0`; o ajuste
não amplia a matriz de compatibilidade.

## Capturas reais da interface

As imagens foram capturadas dos widgets reais do aplicativo em execução, a
1366 × 768, com conteúdo sintético criado pelo script de captura. Não contêm
arquivos ou documentos da UFAL. A captura em tema e idioma cobre PT/EN e claro/
escuro; os outros estados também estão no diretório
[`screenshots`](screenshots/).

| Estado | Captura |
| --- | --- |
| Fila — tema escuro, português | ![Fila LocalConvert escura em português](screenshots/v2.0-rc1-queue-dark-pt.png) |
| Fila — tema claro, inglês | ![Fila LocalConvert clara em inglês](screenshots/v2.0-rc1-queue-light-en.png) |
| Sobre — tema claro, português | ![Aba Sobre centralizada](screenshots/v2.0-rc1-preferences-about-light-pt.png) |
| Formatos — tema escuro, inglês | ![Popup de formatos agrupados](screenshots/v2.0-rc1-search-groups-dark-en.png) |
| Componentes — tema claro, inglês | ![Disponibilidade de componentes](screenshots/v2.0-rc1-preferences-components-light-en.png) |
| Opções PNG | ![Compressão PNG](screenshots/v2.0-rc1-compression-png-dark-pt.png) |
| Opções TIFF | ![Compressão TIFF sem espaço excedente](screenshots/v2.0-rc1-compression-tiff-dark-pt.png) |
| Opções WebP avançadas | ![Redimensionamento WebP](screenshots/v2.0-rc1-webp-advanced-light-en.png) |
| Conversão em andamento | ![Estado de processamento](screenshots/v2.0-rc1-processing-dark-pt.png) |
| Conversão concluída | ![Resumo de resultado](screenshots/v2.0-rc1-result-light-en.png) |

Capturas de antes e depois: [v1.1.0](screenshots/v1.1.0-before.png) e
[candidata RC1](screenshots/v2.0-rc1-queue-dark-pt.png).

## Validação executada

- Ruff: aprovado. Formatação Ruff: aprovada, 50 arquivos.
- Pytest: **116 aprovados, 17 ignorados**, sem falhas. Os ignorados são 16
  casos de áudio/vídeo que requerem FFmpeg/FFprobe locais e 1 teste que depende
  de privilégio para criar symlink no Windows.
- Layout Qt em `QT_SCALE_FACTOR` 1,0, 1,25 e 1,5: 1 teste aprovado em cada
  processo separado. Foram cobertos ambos os temas e idiomas por testes e
  capturas; o redimensionamento e os fluxos de fila também estão na suíte.
- Benchmark sintético de TIFF RGB de 100 MP para JPEG, qualidade 85: mediana
  0,370 s, pico 78,0 MiB, entrada 300,0 MiB, saída 3,8 MiB. O resultado de
  referência publicado é 0,370 s e 77,9 MiB. Os valores são consistentes; o
  núcleo de conversão e o benchmark não mudaram.
- Build Windows x64 com PyInstaller 6.22.3: concluído. Smoke test do bundle
  direto e do ZIP extraído, a partir de diretórios de trabalho diferentes:
  ambos encerraram com código 0. Cada execução reabriu Configurações sete vezes,
  importou uma imagem sintética e concluiu a conversão.
- Integridade do pacote conferida: `pypdfium2_raw/version.json`, assets da marca,
  ícone ICO, LICENSE e avisos de terceiros presentes no bundle. SHA-256 do ZIP
  verificado: `bb077b477d854c0a5f6e8cba417591d9d3ac25196e5edd584477f28a4545e937`.
- Links locais verificados em 18 arquivos Markdown: todos resolvem. `git diff
  --check` não encontrou erros de whitespace.

### Comparação de artefato e inicialização

Medições feitas no mesmo Windows x64. Inicialização é o tempo até o processo
atingir input-idle (janela iniciada oculta); memória é o working set após 2 s
ocioso. Cada número é a mediana de três execuções curtas.

| Medida | v1.1.0 | v2.0.0-rc.1 | Diferença |
| --- | ---: | ---: | ---: |
| Inicialização até input-idle | 349 ms | 299 ms | −50 ms |
| Memória em repouso após 2 s | 121,4 MiB | 123,1 MiB | +1,7 MiB |
| Executável | 10.199.107 B | 10.252.204 B | +53.097 B (0,52%) |
| ZIP portátil | 72.993.505 B | 73.051.562 B | +58.057 B (0,08%) |

O teste de inicialização mede prontidão do loop de eventos e não o primeiro
quadro desenhado. Três execuções servem como comparação local indicativa, não
como benchmark estatístico.

## Limitações e homologação restante

- Os testes foram executados em Windows 11, Python 3.14.6 e Qt/PySide6 local.
  Não foi possível executar o GitHub Actions remoto nem as matrizes Linux e
  Python 3.12 sem push; nenhum push foi feito.
- Os fatores 100%, 125% e 150% foram simulados pelo fator de escala do Qt em
  processos separados. A escala física configurada no Windows não foi alterada.
- A automação de desktop foi interrompida por Escape antes de abrir a janela do
  executável. Assim, o fluxo de Configurações no pacote foi validado pelo smoke
  test empacotado e pela suíte Qt, mas falta a inspeção visual manual da janela
  final e da barra de título DWM no desktop.
- FFmpeg/FFprobe não estão instalados; os testes dependentes ficaram ignorados.
  A integração de mídia precisa de validação em um ambiente que possua esses
  componentes.

A candidata não foi publicada e não representa uma release estável.
