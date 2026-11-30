# LocalConvert

LocalConvert converte e comprime imagens em lote no computador. A interface tem
tema escuro e funciona em português brasileiro e inglês. Após a instalação, o
aplicativo opera sem conexão, upload ou telemetria.

O projeto nasceu da experiência do autor como bolsista na Universidade Federal
de Alagoas (UFAL), trabalhando com digitalização de mapas, obras raras e documentos
acadêmicos. Conversores online exigiam o envio de arquivos grandes e criavam
riscos de privacidade. O LocalConvert evolui os scripts locais usados para
automatizar esse trabalho. É um projeto pessoal e independente, sem vínculo
institucional. Os testes e benchmarks usam exclusivamente imagens sintéticas.

## Executar

Instale Python 3.12 a 3.14 e o [uv](https://docs.astral.sh/uv/getting-started/installation/).
Os comandos abaixo usam Python 3.14. A instalação inicial baixa as dependências
fixadas em [`uv.lock`](uv.lock).

```sh
uv sync --locked --no-dev --python 3.14
uv run --no-sync --offline python -m localconvert
```

## Converter um lote

1. Adicione um ou mais arquivos pelo seletor. Use **Adicionar pasta** ou arraste arquivos e pastas para a janela. A seleção de pastas inclui imagens reconhecíveis pela extensão diretamente na pasta. Para extensões fora do filtro, selecione **Todos os arquivos**.
2. Escolha o formato de saída e configure a qualidade ou compressão. Para redimensionar, defina o tamanho máximo do lado maior. As proporções são mantidas e as imagens menores conservam seu tamanho.
3. Escolha uma pasta de destino e clique em **Converter lote**. A fila mostra o formato detectado pelo conteúdo, os tamanhos e o estado de cada arquivo. Selecione uma linha para ler os detalhes.
4. Consulte o total de bytes das conversões bem-sucedidas e a economia ou o aumento de tamanho. Use **Cancelar** para interromper o lote na próxima etapa segura. As saídas já concluídas ficam na pasta de destino.

| Formato | Opções de saída | Transparência |
| --- | --- | --- |
| JPEG | Qualidade de 1 a 100, com perdas | Fundo branco |
| PNG | Nível de compressão de 0 a 9, sem perdas | Mantida |
| TIFF | Deflate sem perdas ou sem compressão | Mantida |
| WebP | Qualidade de 1 a 100 ou modo sem perdas | Mantida |
| BMP | Sem compressão | Fundo branco |

Os formatos de entrada são os mesmos, dentro das variantes reconhecidas pelo
Pillow. A interface só oferece WebP quando o codec está disponível e só oferece
Deflate TIFF quando o Pillow tem suporte a libtiff.

## TIFF de grande porte

Imagens comuns continuam no Pillow, com limites de entrada de 60 MP, 32.768
pixels por lado e 512 MiB. TIFFs, incluindo BigTIFF, que excedem esses limites
entram no libvips. A rota aceita até **1 gigapixel, 100.000 pixels por lado e
4 GiB por arquivo**, na primeira página e com até 8 bits por canal.

| Saída a partir de TIFF grande | Limite ou comportamento |
| --- | --- |
| JPEG | Até 65.500 pixels por lado, com compressão com perdas. |
| PNG | Gravação em sequência, com compressão sem perdas. |
| TIFF | Gravação em faixas, com Deflate ou sem compressão. Usa BigTIFF quando o raster de saída tem pelo menos 2 GiB antes da compressão. |
| WebP | Até 16.383 pixels por lado e 16 MP na saída. Redimensione quando necessário. |
| BMP | Até 16 MP na saída. Redimensione quando necessário. |

O libvips lê TIFFs por faixas em sequência. TIFFs em blocos também permitem
acesso aleatório direto para corrigir a orientação. Em TIFFs por faixas com
orientação que exige acesso fora de ordem, o app gira apenas uma saída de até
16 MP em memória. Blocos ou faixas com alocações excessivas e variantes
incompatíveis têm erro individual. A conversão usa espaço em disco para a
saída em preparação. As proteções dos decodificadores continuam ativas.

## Privacidade e integridade

- A interface indica que o processamento acontece localmente. Escolha arquivos já baixados e volumes locais para uso offline. A sincronização de pastas e os compartilhamentos dependem do sistema operacional.
- Os originais são abertos somente para leitura. A saída é preparada no destino e publicada sem sobrescrita. As colisões usam sufixos numerados, inclusive quando processos distintos salvam ao mesmo tempo. Em POSIX, o destino precisa suportar hard links para essa publicação. No Windows, usa-se renomeação sem substituição.
- A saída contém a primeira página ou quadro com a orientação aplicada aos pixels. O aplicativo descarta metadados de origem, incluindo EXIF, perfis ICC, resolução de impressão e tags GeoTIFF. JPEG e BMP preenchem a transparência com branco.
- Guarde os originais para preservação documental e uso geoespacial. Use JPEGs como cópias de acesso.
- Durante cancelamento, o libvips interrompe a avaliação quando o codec responde ao sinal. Uma chamada nativa sem ponto de interrupção pode precisar terminar primeiro. As saídas já publicadas ficam no destino. Um encerramento forçado pode deixar um arquivo `.localconvert-*`.

## Arquitetura e testes

- `src/localconvert/core.py` contém detecção, validação, transformação, gravação e agregação de resultados. O núcleo usa Pillow para imagens comuns e encaminha TIFFs grandes para o libvips.
- `src/localconvert/large_tiff.py` aplica os limites de TIFF e dos encoders e mantém o processamento incremental.
- `src/localconvert/jobs.py` executa leitura de pastas e conversões em `QThread`. A thread de conversão envia um resultado por arquivo e verifica o sinal de cancelamento entre as etapas.
- `src/localconvert/window.py`, `theme.py` e `strings.py` implementam a fila, as opções por formato, o tema e os dois idiomas com PySide6 Essentials.
- `tests/` cobre os codecs, falhas por arquivo, colisões concorrentes, limites, cancelamento, metadados e fluxos Qt. O GitHub Actions testa no Windows e Linux, confere o SHA-256 do ZIP e testa os cinco formatos a partir de PNG e de um BigTIFF de 69 MP no executável extraído.

```sh
uv sync --locked --python 3.14
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync pytest -q
```

## Gerar o executável Windows

Em Windows x64, com CPython x64, execute:

```powershell
uv sync --locked --group build --no-dev --python 3.14
uv run --no-sync python scripts/build_windows.py
.\dist\LocalConvert\LocalConvert.exe
```

O executável do PyInstaller está em `dist/LocalConvert/`. Distribua a pasta
inteira em ZIP para que as DLLs, os plugins Qt e os avisos de licenças acompanhem
o executável. O pacote portátil roda sem uma instalação separada de Python.
O script também gera o ZIP portátil e o arquivo de verificação SHA-256 em
`dist/`. O binário é distribuído sem assinatura digital.
Consulte os [avisos de terceiros](THIRD_PARTY_NOTICES.md).

## Benchmark reproduzível

O script gera TIFFs RGB sintéticos em blocos e sem compressão. Cada rodada
executa a conversão em um processo novo e mede tempo, pico de memória
residente e tamanhos. O tempo exclui a geração das imagens, os hashes e o
lançamento do interpretador. Os hashes de origem são verificados antes e
depois. A comparação a 50 MP usa a mesma entrada em ambos os motores.

```sh
uv run --no-sync --offline python scripts/benchmark.py --megapixels 50 --compare
uv run --no-sync --offline python scripts/benchmark.py --megapixels 100 250 500 1000
```

O JSON registra os valores completos por rodada. Para executar a série até
1 GP, use um volume temporário com pelo menos 4 GiB livres. No Windows, o
pico vem do `PeakWorkingSetSize`. Em Linux e macOS, vem de `ru_maxrss`.
Os tempos dependem do sistema, do cache e do conteúdo das imagens.

Medições no Windows 11 x64 com Python 3.14.6 e saída JPEG a 85. O tempo é a
mediana de três conversões. O pico é o maior valor entre as três rodadas.

| Pixels | Motor | Tempo | Pico de RAM | Entrada | Saída |
| --- | --- | ---: | ---: | ---: | ---: |
| 50 MP | Pillow | 0,312 s | 221,1 MiB | 150,0 MiB | 1,9 MiB |
| 50 MP | libvips | 0,243 s | 74,4 MiB | 150,0 MiB | 1,9 MiB |
| 100 MP | libvips | 0,334 s | 74,4 MiB | 300,0 MiB | 3,8 MiB |
| 250 MP | libvips | 0,587 s | 108,6 MiB | 750,0 MiB | 9,6 MiB |
| 500 MP | libvips | 1,240 s | 126,9 MiB | 1.470,0 MiB | 19,2 MiB |
| 1 GP | libvips | 2,248 s | 182,6 MiB | 2.903,3 MiB | 38,3 MiB |

## Auditoria da versão

A revisão verificou a lista permitida de formatos, as proteções do Pillow,
o carregador TIFF explícito do libvips, os limites nativos, o cancelamento, a
publicação sem substituição e o tratamento de caminhos como texto na
interface. Os testes usam dados sintéticos e conferem falhas individuais,
metadados descartados, colisões e a preservação dos originais. O aplicativo
executa sem chamadas próprias de rede. Os codecs nativos são executados no
processo local da aplicação.

O comando `uv audit --locked` consultou 21 pacotes Python resolvidos, sem apontar vulnerabilidades conhecidas. Para
o runtime nativo, consulte também os avisos do libvips e as fontes listadas
pelo fornecedor do binário. [Avisos de segurança do libvips](https://github.com/libvips/libvips/security/advisories).

## Licença

[MIT](LICENSE) para o código do LocalConvert. As dependências distribuídas
mantêm suas licenças e [avisos](THIRD_PARTY_NOTICES.md).
