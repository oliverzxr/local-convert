# Homologação final — LocalConvert v2.0.0

Esta revisão registra as capturas e as verificações do candidato de release
feito em Windows 11 x64 com Python 3.14.6. Os exemplos usam somente arquivos
sintéticos. As imagens foram capturadas da aplicação real com
`scripts/capture_screenshots_round4.py`; não são mockups.

## Evolução visual da v2.0

| v1.1.0 | v2.0.0 |
| --- | --- |
| ![Interface 1.1.0 antes do redesign](screenshots/v1.1.0-before.png) | ![Interface 2.0.0](screenshots/v2.0.0-queue-dark-pt.png) |

A fila ganhou mais espaço, as opções de saída passaram a ser contextuais e a
marca Transform aparece na janela. A busca fica no popup e preserva a seleção
durante a digitação; idioma, aparência, qualidade JPEG e modos de destino ficam
organizados em uma janela de preferências. A pasta padrão é Documentos/LocalConvert
e é criada somente ao iniciar uma conversão. A interface continua em Qt Widgets
e usa o mesmo motor de conversão. [Decisões e protótipos](design-decisions-v2.md) ·
[tokens e componentes](design-system-v2.md) ·
[revisão visual](visual-review-v2.0.0.md) ·
[homologação da rodada 3](visual-review-v2-round3.md) ·
[refinamento da rodada 4](visual-review-v2-round4.md).

## Capturas oficiais

| Português · escuro | Português · claro |
| --- | --- |
| ![Fila em português, tema escuro](screenshots/v2.0.0-queue-dark-pt.png) | ![Fila em português, tema claro](screenshots/v2.0.0-queue-light-pt.png) |

| English · dark | English · light |
| --- | --- |
| ![Queue in English, dark theme](screenshots/v2.0.0-queue-dark-en.png) | ![Queue in English, light theme](screenshots/v2.0.0-queue-light-en.png) |

A aba Sobre também foi capturada em todas as combinações de idioma e tema:
[português escuro](screenshots/v2.0.0-preferences-about-dark-pt.png) ·
[português claro](screenshots/v2.0.0-preferences-about-light-pt.png) ·
[English dark](screenshots/v2.0.0-preferences-about-dark-en.png) ·
[English light](screenshots/v2.0.0-preferences-about-light-en.png).
As demais capturas de estados estão em `docs/screenshots/v2.0.0-*.png`.

## Verificações locais

- `pytest -q -ra`: **118 aprovados, 17 ignorados**, código de saída 0.
  Dezesseis testes de áudio/vídeo foram ignorados porque FFmpeg/FFprobe não
  estão instalados neste ambiente Windows; um teste de symlink exige
  privilégio que não está disponível. A matriz de CI Linux instala FFmpeg e
  executa essa cobertura opcional.
- `ruff check .`: aprovado. `ruff format --check .`: 50 arquivos já formatados.
- `git diff --check`: aprovado.
- O executável portátil executou `--smoke-test` com código 0 no bundle de build
  e no ZIP extraído, a partir de diretórios de trabalho diferentes. O smoke
  exercita formatos, conversões sintéticas, abertura repetida das
  configurações e os visualizadores locais de licença.
- O smoke do bundle também passou com `QT_SCALE_FACTOR` 1.0, 1.25 e 1.5.
  Esses fatores simulam o escalonamento do Qt; o DPI físico do Windows não foi
  alterado neste ambiente.
- O pacote contém 539 entradas, incluindo `pypdfium2_raw/version.json`, assets
  da marca, ícones Lucide, `LICENSE`, `THIRD_PARTY_NOTICES.md` e os avisos
  individuais de terceiros.

## Tamanho e desempenho

O ZIP portátil Windows x64 tem 73.056.378 bytes; o executável tem 10.254.237
bytes. A ZIP da v1.1.0 preservada tem 72.993.505 bytes, uma diferença de
62.873 bytes (0,086%). O executável v1.1.0 tinha 10.199.107 bytes, diferença
de 55.130 bytes (0,54%).

No benchmark de um TIFF RGB sintético sem compressão de 100 megapixels para
JPEG qualidade 85, três execuções produziram mediana de 0,337361 s e pico
máximo de RSS de 81.719.296 bytes (77,93 MiB). Uma medição de referência da
v1.1.0 nas mesmas condições registrou 0,370 s e 77,9 MiB. O primeiro dos três
ensaios v2.0.0 levou 1,186644 s, seguido por 0,337361 s e 0,290111 s; o tempo
é sensível a aquecimento de cache e carga local. Essa amostra curta não é uma
garantia de desempenho.

Para abertura, três inicializações por versão foram medidas do início do
processo até a janela principal, com amostra de working set após dois
segundos. As medianas foram 1.380,6 ms e 125,2 MiB na v1.1.0, e 1.411,4 ms e
126,7 MiB na v2.0.0. A pequena diferença observada é compatível com o ruído
de uma amostra local; não indica regressão relevante. O motor e os algoritmos
de conversão não foram alterados nesta rodada.

## Build e publicação

O artefato foi construído em `build/windows-dist-2.0.0` para evitar colisões
com builds anteriores. O ZIP tem o nome
`LocalConvert-2.0.0-Windows-x64.zip`; seu checksum SHA-256 é
`facf1d1594267ed5545c3bc3347374c84bbaa850cabc153f90e7d440c5823d92`.

O pull request [#2](https://github.com/oliverzxr/local-convert/pull/2) passou
em todos os cinco jobs do
[GitHub Actions, execução 9](https://github.com/oliverzxr/local-convert/actions/runs/49008838070):
Windows/Python 3.12 e 3.14, Linux/Python 3.12 e 3.14, e build/smoke do
portátil Windows.

Na execução inicial da branch, quatro testes presumiam português sem fixar o
idioma; os runners iniciaram em inglês. O fixture passou a salvar `pt_BR`, sem
mudar a seleção de idioma do produto. Também houve duas execuções Windows/
Python 3.14 que saíram com código 1 logo após a saída do Pytest indicar 118
aprovados e 17 ignorados, sem teste falho ou traceback; uma repetição e o job
equivalente do pull request retornaram código 0. Para tornar o encerramento
explícito, o fixture agora cancela/aguarda qualquer job Qt restante, fecha
widgets de topo e processa exclusões adiadas. A suíte repetida duas vezes no
Windows local depois dessa alteração retornou código 0. Em seguida, o commit
`b6af074` passou nos cinco jobs da
[execução final do GitHub Actions](https://github.com/oliverzxr/local-convert/actions/runs/49009860515),
incluindo as quatro combinações de SO/Python e o build/smoke do ZIP portátil.

A release estável [`v2.0.0`](https://github.com/oliverzxr/local-convert/releases/tag/v2.0.0)
foi publicada como Latest após a aprovação dos testes. Os links do
[ZIP portátil](https://github.com/oliverzxr/local-convert/releases/download/v2.0.0/LocalConvert-2.0.0-Windows-x64.zip)
e do [checksum](https://github.com/oliverzxr/local-convert/releases/download/v2.0.0/LocalConvert-2.0.0-Windows-x64.zip.sha256)
foram baixados diretamente. O arquivo publicado mede 73.056.378 bytes e seu
SHA-256 confere com o build local:
`facf1d1594267ed5545c3bc3347374c84bbaa850cabc153f90e7d440c5823d92`. A release
anterior [`v1.1.0`](https://github.com/oliverzxr/local-convert/releases/tag/v1.1.0)
e seus artefatos permanecem disponíveis.
