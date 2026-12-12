# Desenvolvimento, pacote portátil e benchmarks

## Execução local

Use CPython 3.12 a 3.14 e [uv](https://docs.astral.sh/uv/getting-started/installation/).
A primeira instalação obtém as dependências fixadas em `uv.lock`; o uso
posterior funciona offline.

~~~powershell
uv sync --locked --no-dev --python 3.14
uv run --no-sync --offline python -m localconvert
~~~

## Arquitetura

[`registry.py`](../src/localconvert/registry.py) reúne formatos, combinações,
capacidades e motores. Adaptadores de imagens, PDF, documentos, planilhas e
mídia compartilham opções limitadas e publicação atômica. Pillow e libvips
compartilham o caminho TIFF; o segundo lê arquivos compatíveis por faixas ou
blocos. Workers Qt fazem identificação e conversão fora da thread da interface.

## Validação

~~~powershell
uv sync --locked --extra extended-images --python 3.14
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync pytest -q
~~~

Testes de áudio e vídeo usam os executáveis opcionais quando disponíveis. O
GitHub Actions cobre Windows e Linux e valida o ZIP Windows extraído.

## Build portátil Windows x64

~~~powershell
uv sync --locked --group build --no-dev --python 3.14
uv run --no-sync python scripts/build_windows.py
.\build\windows-dist-2.0.0.dev9\LocalConvert\LocalConvert.exe
~~~

O build usa destinos e áreas de trabalho do PyInstaller versionados:
`build/windows-dist-<versão>` e `build/pyinstaller-<versão>`. Uma recompilação
limpa somente esses dois caminhos da versão atual, após verificar que resolvem
dentro de `build/`; o bundle preservado da v1.1.0 não é limpo. Após o PyInstaller,
o script confere o executável, todos os assets da interface e da marca, os ícones
Lucide e `pypdfium2_raw/version.json` antes de criar o ZIP. O pacote portátil e seu
SHA-256 são gravados em `dist/`. Extraia o ZIP inteiro para manter DLLs e avisos
de licença. O app funciona sem Python e sem elevação administrativa. O
executável não é assinado digitalmente.

Para exportar novamente os SVGs mestres para PNG, ICO e protótipos:

~~~powershell
uv run --no-sync python scripts/export_brand.py
~~~

## Método e resultados dos benchmarks

O script gera TIFFs RGB sintéticos sem compressão, converte em processos
separados, registra tempo, pico de memória residente e tamanho dos arquivos,
e confere os hashes dos originais. A medição exclui geração e hashing. Reserve
pelo menos **4 GiB** no volume do corpus JPEG até 1 GP.

~~~powershell
uv run --no-sync --offline python scripts/benchmark.py --megapixels 50 --compare
uv run --no-sync --offline python scripts/benchmark.py --megapixels 100 250 500 1000
~~~

Medições em Windows x64, Python 3.14.6, JPEG a 85. O tempo é a mediana de três
execuções por tamanho; o pico é o maior das três rodadas.

| Entrada | Tempo | Pico de RAM | Tamanho original | Saída |
| --- | ---: | ---: | ---: | ---: |
| 100 MP | 0,370 s | 77,9 MiB | 300,0 MiB | 3,8 MiB |
| 250 MP | 0,647 s | 114,9 MiB | 750,0 MiB | 9,6 MiB |
| 500 MP | 1,108 s | 133,9 MiB | 1.470,0 MiB | 19,2 MiB |
| 1 GP | 2,521 s | 189,6 MiB | 2.903,3 MiB | 38,3 MiB |

Os dados são sintéticos; hardware e método limitam a comparação com outros
sistemas.
