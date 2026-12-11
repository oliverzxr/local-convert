# Formatos e conversões

Adicione arquivos ou pastas, escolha uma categoria, um formato de saída e um
destino. Pastas são lidas sem percorrer subpastas. Quando o formato permite, a
fila identifica o tipo pelo conteúdo; TXT, CSV e TSV usam a extensão para
distinguir as variantes. CSV usa vírgula e TSV usa tabulação. A lista mostra
destinos compatíveis com todos os arquivos selecionados. Para conversões com
rotas diferentes, selecione as linhas desejadas e marque **Converter só a
seleção**. A coluna **Estado** e o painel da linha explicam os erros.

## Matriz de compatibilidade

| Entrada | Saídas testadas | Observações |
| --- | --- | --- |
| JPEG, PNG, TIFF, BigTIFF, WebP, BMP, GIF, AVIF, JPEG 2000, TGA, PPM e PGM | JPEG, PNG, TIFF, WebP, BMP, GIF, AVIF, JPEG 2000, TGA, PPM, PGM e PDF | Saídas de imagem usam o primeiro quadro ou página, com aviso. PDF inclui os quadros selecionados. |
| ICO e SVG estático | Os mesmos destinos de imagem e PDF | SVG aceita gráficos autocontidos. Recursos externos, scripts e animações são bloqueados. ICO é entrada. |
| HEIC/HEIF e JPEG XL | Destinos de imagem e PDF com o extra Python. O extra também habilita os dois formatos como saída de imagens. | Disponíveis quando os plugins opcionais estão instalados. |
| PDF | JPEG, PNG, TIFF, WebP, BMP, TXT e PDF | DPI de 36 a 600. Páginas podem ser selecionadas com `1,3-5`. Uma página rasterizada gera uma imagem. Várias páginas geram um ZIP com imagens numeradas. |
| DOCX, ODT, RTF, TXT e HTML | DOCX, TXT, HTML e PDF | Conversão de texto. Estrutura visual, imagens, campos, estilos e objetos incorporados podem ser descartados. TXT e HTML usam UTF-8. |
| XLSX, ODS, CSV e TSV | XLSX, CSV e TSV | Valores e fórmulas viram texto protegido contra avaliação em planilhas. Estilos e tipos de célula são descartados. Exportar várias abas para CSV ou TSV gera um ZIP numerado. |
| PPTX e ODP | TXT e PDF de texto | O PDF mantém a ordem dos slides, com quebra entre slides. Layout, imagens e animações são descartados. |
| MP3, WAV, FLAC, AAC, M4A, OGG e Opus | MP3, WAV, FLAC, AAC, M4A, OGG e Opus | Requer FFmpeg/FFprobe locais e os encoders correspondentes. |
| MP4, MKV, AVI, MOV, WebM, WMV e MPEG | MP4, MKV, AVI, MOV, WebM, WMV, MPEG e os formatos de áudio acima | A extração de áudio só aparece quando há uma faixa de áudio. A conversão usa a primeira faixa compatível e descarta as demais. |

## Comportamento das conversões

- Para unir imagens, escolha PDF e marque **Unir imagens em um PDF**. A ordem
  segue a fila. Intervalo em branco inclui todas as páginas ou quadros.
- A extração de PDF para TXT usa a camada de texto disponível. Digitalizações
  sem texto exigem OCR externo.
- PDF para PDF recompacta os fluxos das páginas e permite selecionar páginas.
  Anotações, estrutura, formulários e metadados podem se perder; o resultado
  pode ficar maior.
- LibreOffice headless oferece filtros para DOC, XLS e PPT e exportação Office
  com layout. Uma avaliação encontrou um requisito ainda pendente para usá-lo
  no Windows portátil: conter rede e subprocessos sem privilégios
  administrativos. Por isso, essas rotas ficam fora da matriz.
- PDF para DOCX fiel, DjVu e JPEG XR também ficam fora da matriz.

Referência: [parâmetros de inicialização do LibreOffice](https://help.libreoffice.org/latest/en-US/text/shared/guide/start_parameters.html).

## Dependências opcionais

- **Áudio e vídeo:** FFmpeg e FFprobe locais no `PATH`, em `tools/ffmpeg/bin`
  ao lado do executável ou no diretório definido por
  `LOCALCONVERT_FFMPEG_DIR`. Reinicie o app após configurar. A fila indica
  quando o par está ausente e consulta os encoders disponíveis.
  Os binários têm licença e distribuição próprias. Consulte
  [FFmpeg](https://ffmpeg.org/download.html) e as
  [informações legais](https://ffmpeg.org/legal.html).
- **HEIC/HEIF e JPEG XL:** em execução Python, instale
  `uv sync --locked --extra extended-images`. As wheels opcionais têm termos
  GPL e não entram no ZIP portátil. Leia
  [avisos de terceiros](../THIRD_PARTY_NOTICES.md).
