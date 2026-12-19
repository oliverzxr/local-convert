<p align="center">
  <img src="src/localconvert/assets/localconvert.svg" width="84" alt="Marca Transform do LocalConvert: duas formas direcionais integradas">
</p>

<h1 align="center">LocalConvert</h1>

<p align="center">Transforme arquivos. Mantenha tudo local.</p>

<p align="center">
  <a href="README.en.md">English</a> · <strong>Português (Brasil)</strong>
</p>

<p align="center">
  <a href="https://github.com/oliverzxr/local-convert/releases/download/v2.0.1/LocalConvert-2.0.1-Windows-x64.zip"><img alt="Baixar LocalConvert 2.0.1 portátil para Windows x64" src="https://img.shields.io/badge/Baixar%20port%C3%A1til%20Windows%20x64%20v2.0.1-6556C8?style=for-the-badge"></a>
</p>

<p align="center">
  <a href="https://github.com/oliverzxr/local-convert/releases/tag/v2.0.1"><img alt="Última versão estável 2.0.1" src="https://img.shields.io/badge/%C3%BAltima%20est%C3%A1vel-2.0.1-6556C8"></a>
  <a href="LICENSE"><img alt="Licença MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-58a68d"></a>
  <img alt="Windows x64 e Linux" src="https://img.shields.io/badge/plataforma-Windows%20x64%20%7C%20Linux-45566c">
  <a href="https://github.com/oliverzxr/local-convert/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/oliverzxr/local-convert/actions/workflows/ci.yml/badge.svg?branch=main"></a>
</p>

O LocalConvert é um aplicativo desktop de código aberto para converter imagens,
PDFs, documentos, planilhas, apresentações, áudio e vídeo em lote.

**Origem do projeto.** O LocalConvert surgiu de uma necessidade prática na
digitalização de mapas e acervos no LAGED, na Universidade Federal de Alagoas
(UFAL). Enviar arquivos grandes a serviços online dificultava a rotina e
trazia preocupações de privacidade. O LocalConvert é um projeto pessoal e
independente, sem vínculo ou endosso institucional. Demonstrações e benchmarks
usam arquivos sintéticos.

## Por que usar

- **Privado e offline:** o processamento acontece no próprio computador, sem
  upload ou telemetria; depois da instalação inicial, o uso não exige rede.
- **Lotes com formatos mistos:** a fila identifica formatos, apresenta destinos
  compatíveis e informa erros por arquivo.
- **Memória controlada:** TIFFs grandes são processados em faixas ou blocos por
  demanda; os limites para arquivos e decodificadores continuam ativos.
- **Saída previsível:** originais são preservados, resultados não sobrescrevem
  arquivos existentes e formatos com perdas exibem seus avisos.

## Conversão concluída

Duas imagens sintéticas foram unidas em um único PDF. O resultado mostra os
dois arquivos de entrada como convertidos e o tamanho do PDF compartilhado.

![Conversão concluída de duas imagens sintéticas em um PDF](docs/screenshots/v2.0.1-merged-pdf-pt.png)

[Evolução da interface e capturas da v2.0.0](docs/visual-review-v2.0.0.md)

## Desempenho medido

O benchmark publicado converteu TIFFs RGB sintéticos sem compressão para JPEG
com qualidade 85 no Windows x64 com Python 3.14.6. O tempo é a mediana de três
execuções por tamanho e o pico de memória residente é o maior das três.
A medição exclui a geração das entradas e a conferência dos hashes.

| Entrada | Tempo | Pico de RAM | Tamanho original | Saída |
| --- | ---: | ---: | ---: | ---: |
| 100 MP | 0,370 s | 77,9 MiB | 300,0 MiB | 3,8 MiB |
| 250 MP | 0,647 s | 114,9 MiB | 750,0 MiB | 9,6 MiB |
| 500 MP | 1,108 s | 133,9 MiB | 1.470,0 MiB | 19,2 MiB |
| 1 GP | 2,521 s | 189,6 MiB | 2.903,3 MiB | 38,3 MiB |

[Método e comandos para reproduzir o benchmark](docs/desenvolvimento.md)

## Instalar e desenvolver

Use CPython 3.12 a 3.14 e [uv](https://docs.astral.sh/uv/getting-started/installation/).
Para instalar as dependências e abrir o aplicativo:

~~~powershell
uv sync --locked --no-dev --python 3.14
uv run --no-sync --offline python -m localconvert
~~~

O pacote portátil para Windows inclui o executável e as DLLs. Extraia a pasta
inteira; não requer Python nem privilégios administrativos. O binário não tem
assinatura digital. [Baixar ZIP portátil Windows x64 v2.0.1](https://github.com/oliverzxr/local-convert/releases/download/v2.0.1/LocalConvert-2.0.1-Windows-x64.zip) · [SHA-256](https://github.com/oliverzxr/local-convert/releases/download/v2.0.1/LocalConvert-2.0.1-Windows-x64.zip.sha256).

- [Formatos e combinações](docs/compatibilidade.md)
- [Limitações e segurança](docs/limites.md)
- [Desenvolvimento, build e benchmarks](docs/desenvolvimento.md)
- [Licenças e avisos de terceiros](THIRD_PARTY_NOTICES.md)
- [Histórico de versões](CHANGELOG.md)
- [Roadmap](ROADMAP.md)
- [Prototipação e revisão visual da v2.0](docs/visual-review-v2.md)
- [Homologação final da v2.0.0](docs/visual-review-v2.0.0.md)
- [Projeto em inglês](README.en.md)

## Licença

O código do LocalConvert usa a licença [MIT](LICENSE). Dependências e avisos
mantêm seus próprios termos; leia [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)
antes de redistribuir o pacote portátil.
