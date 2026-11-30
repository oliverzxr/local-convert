# LocalConvert

Conversor desktop de arquivos em lote, offline, privado e open source. O projeto
nasceu da digitalização de mapas e acervos na Universidade Federal de Alagoas
(UFAL), onde o envio de arquivos grandes a conversores online complicava a
rotina e a privacidade. É um projeto pessoal e independente. Os testes e
benchmarks usam dados sintéticos.

![Fila de conversão de PDF em português](docs/screenshots/workspace-pt.png)

## Executar

Use CPython 3.12 a 3.14 e [uv](https://docs.astral.sh/uv/getting-started/installation/).
A instalação inicial obtém as dependências fixadas em [uv.lock](uv.lock).
O uso posterior funciona offline.

~~~powershell
uv sync --locked --no-dev --python 3.14
uv run --no-sync --offline python -m localconvert
~~~

Adicione arquivos ou pastas, escolha uma categoria, um formato de saída e um
destino. Pastas são lidas sem percorrer subpastas. A fila identifica o tipo pelo
conteúdo quando o formato permite. TXT, CSV e TSV usam a extensão para distinguir
variantes de texto. CSV usa vírgula e TSV usa tabulação. A lista de destinos considera as combinações em comum. Se os
arquivos precisarem de rotas diferentes, selecione as linhas desejadas e marque
**Converter só a seleção**. A coluna **Estado** e o painel da linha mostram erros
com o motivo.

## Matriz de compatibilidade

| Entrada | Saídas testadas | Observações |
| --- | --- | --- |
| JPEG, PNG, TIFF, BigTIFF, WebP, BMP, GIF, AVIF, JPEG 2000, TGA, PPM e PGM | JPEG, PNG, TIFF, WebP, BMP, GIF, AVIF, JPEG 2000, TGA, PPM, PGM e PDF | Os derivados de imagem usam o primeiro quadro ou página com aviso. PDF inclui os quadros selecionados. |
| ICO e SVG estático | Os mesmos destinos de imagem e PDF | SVG aceita gráficos autocontidos. Recursos externos, scripts e animações são bloqueados. ICO é entrada. |
| HEIC/HEIF e JPEG XL | Destinos de imagem e PDF com o extra Python. O extra também habilita HEIC e JPEG XL como saída de imagens. | Disponíveis quando os plugins opcionais estão instalados. |
| PDF | JPEG, PNG, TIFF, WebP, BMP, TXT e PDF | DPI de 36 a 600. Páginas do PDF podem ser selecionadas com `1,3-5`. Uma página rasterizada gera uma imagem. Várias páginas geram um ZIP com imagens numeradas. |
| DOCX, ODT, RTF, TXT e HTML | DOCX, TXT, HTML e PDF | Conversão de texto. Estrutura visual, imagens, campos, estilos e objetos incorporados podem ser descartados. TXT e HTML usam UTF-8. |
| XLSX, ODS, CSV e TSV | XLSX, CSV e TSV | Valores e fórmulas viram texto protegido contra avaliação em planilhas. Estilos e tipos de célula são descartados. Exportar várias abas para CSV ou TSV gera um ZIP numerado. |
| PPTX e ODP | TXT e PDF de texto | O PDF mantém a ordem dos slides, com quebra entre slides. Layout, imagens e animações são descartados. |
| MP3, WAV, FLAC, AAC, M4A, OGG e Opus | MP3, WAV, FLAC, AAC, M4A, OGG e Opus | Requer FFmpeg/FFprobe locais e os encoders correspondentes. |
| MP4, MKV, AVI, MOV, WebM, WMV e MPEG | MP4, MKV, AVI, MOV, WebM, WMV, MPEG e formatos de áudio acima | A extração de áudio só aparece quando há uma faixa de áudio. A conversão usa a primeira faixa compatível e descarta as demais. |

Para unir imagens, selecione saída PDF e marque **Unir imagens em um PDF**.
A ordem segue a fila. Intervalo em branco inclui todas as páginas ou quadros.
A extração de PDF para TXT usa a camada de texto disponível. Digitalizações sem
texto exigem OCR externo. PDF para PDF recompacta fluxos de página e permite
selecionar páginas. Anotações, estrutura do documento, formulários e metadados
podem ser perdidos. A recompactação pode resultar em um arquivo maior.

LibreOffice headless oferece filtros para DOC, XLS, PPT e exportação Office
com layout. A avaliação encontrou um requisito pendente para essa integração
no Windows portátil, a contenção de rede e de subprocessos sem privilégios
administrativos. Essas rotas, PDF para DOCX fiel, DjVu e JPEG XR ficam fora da
matriz. [Parâmetros do LibreOffice](https://help.libreoffice.org/latest/en-US/text/shared/guide/start_parameters.html)

## Dependências opcionais

- Para áudio e vídeo, use FFmpeg e FFprobe locais no `PATH`, em
  `tools/ffmpeg/bin` ao lado do executável ou no diretório indicado por
  `LOCALCONVERT_FFMPEG_DIR`. Reinicie o aplicativo após configurar. A fila indica
  a ausência do par. O aplicativo consulta os encoders instalados e exibe as
  saídas disponíveis. Os binários têm licença e distribuição próprias.
  [Distribuição do FFmpeg](https://ffmpeg.org/download.html)
- Para HEIC/HEIF e JPEG XL em execução com Python, use
  `uv sync --locked --extra extended-images`. As wheels opcionais têm termos GPL
  e estão fora do ZIP portátil. [Avisos de terceiros](THIRD_PARTY_NOTICES.md)

## Limites e segurança

- O aplicativo processa arquivos localmente e não faz upload, telemetria ou
  download de componentes durante o uso. Use arquivos disponíveis em volumes
  locais. A sincronização por terceiros depende das configurações do sistema.
- Originais são lidos em modo somente leitura. A saída é preparada no destino
  e publicada sem sobrescrever. Em POSIX, o destino precisa suportar hard links
  para a publicação. Arquivos temporários são limpos após falha ou cancelamento
  normal. Um encerramento forçado pode deixar arquivos `.localconvert-*`.
- Pillow tem limites de 60 MP, 32.768 pixels por lado e 512 MiB. O libvips atende
  TIFFs compatíveis de até **1 GP, 100.000 pixels por lado e 4 GiB**, com até
  8 bits por canal. Ele lê por faixas ou blocos sob demanda e mantém as
  proteções dos decodificadores. JPEG aceita até 65.500 pixels por lado e WebP
  até 16.383. Para conversões de TIFF grande, saídas fora de JPEG, PNG e TIFF
  exigem redimensionamento para até 16 MP. TIFF de saída passa a BigTIFF se o
  raster antes da compressão ocupa pelo menos 2 GiB. Faixas que exigem rotação
  fora de ordem precisam de uma saída de até 16 MP ou de um TIFF em blocos.
- A renderização de PDF tem limite de 20 MP por página, até 500 páginas
  selecionadas, 384 MiB de entrada e 2 GiB no ZIP de saída. A recompactação
  aceita PDF de até 32 MiB. Imagens para PDF têm limites de 20 MP por quadro,
  500 quadros e 96 MiB de páginas incorporadas. Para mapas maiores, gere
  primeiro um derivado de imagem redimensionado.
- Arquivos Office em ZIP têm limites de volume expandido, tamanho por membro e
  número de membros. Os conversores leem conteúdo diretamente, sem execução
  de macros, scripts, links externos ou fórmulas. PDFium usa o binário padrão
  sem V8. Os codecs nativos rodam no processo local.
- FFmpeg é executado sem shell, com protocolos e demuxers permitidos
  explicitamente, ambiente reduzido e limites de tempo, dimensões, threads e
  tamanho. O cancelamento termina o processo auxiliar. Um codec nativo pode
  precisar terminar a chamada atual antes de responder.
- Derivados podem perder metadados, georreferenciamento, resolução,
  transparência e detalhe. Guarde os originais para preservação documental.
  Use os JPEGs derivados como cópias de acesso.

## Arquitetura e validação

[`registry.py`](src/localconvert/registry.py) reúne tipos, combinações, capacidades
e motores. Os adaptadores de imagens, PDF, documentos, planilhas e mídia
compartilham opções limitadas e publicação atômica. O núcleo de Pillow e
libvips mantém o fluxo de TIFF grande. Os workers Qt detectam arquivos e
convertem lotes fora da thread da interface.

~~~powershell
uv sync --locked --extra extended-images --python 3.14
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync pytest -q
~~~

Os testes de áudio e vídeo usam os executáveis opcionais quando disponíveis.
O GitHub Actions cobre Windows e Linux e valida o ZIP Windows extraído.

## Pacote portátil Windows x64

~~~powershell
uv sync --locked --group build --no-dev --python 3.14
uv run --no-sync python scripts/build_windows.py
.\dist\LocalConvert\LocalConvert.exe
~~~

O build gera o executável, ZIP portátil e SHA-256 em `dist/`. Extraia o ZIP
inteiro para manter as DLLs e os avisos de licença. O pacote roda sem Python
instalado e sem elevação administrativa. O executável é sem assinatura digital.

## Benchmarks

O script gera TIFFs RGB sintéticos sem compressão, converte em processos
separados, registra tempo, pico de memória residente e tamanhos e confere os
hashes dos originais. A medição exclui geração e hashing. Reserve pelo menos
4 GiB no volume usado para o corpus JPEG até 1 GP.

~~~powershell
uv run --no-sync --offline python scripts/benchmark.py --megapixels 50 --compare
uv run --no-sync --offline python scripts/benchmark.py --megapixels 100 250 500 1000
~~~

Medições no Windows x64 com Python 3.14.6 e JPEG a 85. O tempo é a
mediana de três execuções por tamanho e o pico é o maior das três rodadas.

| Entrada | Tempo | Pico de RAM | Tamanho original | Saída |
| --- | ---: | ---: | ---: | ---: |
| 100 MP | 0,370 s | 77,9 MiB | 300,0 MiB | 3,8 MiB |
| 250 MP | 0,647 s | 114,9 MiB | 750,0 MiB | 9,6 MiB |
| 500 MP | 1,108 s | 133,9 MiB | 1.470,0 MiB | 19,2 MiB |
| 1 GP | 2,521 s | 189,6 MiB | 2.903,3 MiB | 38,3 MiB |

## Licença

[MIT](LICENSE) para o código do LocalConvert. As dependências mantêm suas
[licenças e avisos](THIRD_PARTY_NOTICES.md).
