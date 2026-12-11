<p align="center">
  <img src="src/localconvert/assets/localconvert.svg" width="84" alt="Símbolo do LocalConvert: documento com setas de conversão">
</p>

<h1 align="center">LocalConvert</h1>

<p align="center">Conversão de arquivos em lote. Local, privada e eficiente.</p>

<p align="center">
  <a href="README.en.md">English</a> · <strong>Português (Brasil)</strong>
</p>

<p align="center">
  <a href="https://github.com/oliverzxr/local-convert/releases/download/v1.1.0/LocalConvert-1.1.0-Windows-x64.zip"><strong>Baixar versão portátil para Windows x64</strong></a>
</p>

<p align="center">
  <a href="https://github.com/oliverzxr/local-convert/releases/tag/v1.1.0"><img alt="Versão 1.1.0" src="https://img.shields.io/badge/vers%C3%A3o-1.1.0-315f9c"></a>
  <a href="LICENSE"><img alt="Licença MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-58a68d"></a>
  <img alt="Windows x64 e Linux" src="https://img.shields.io/badge/plataforma-Windows%20x64%20%7C%20Linux-45566c">
  <a href="https://github.com/oliverzxr/local-convert/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/oliverzxr/local-convert/actions/workflows/ci.yml/badge.svg?branch=main"></a>
</p>

![Janela do LocalConvert mostrando a conversão de arquivos sintéticos](docs/screenshots/workspace-pt.png)

O LocalConvert é um aplicativo desktop de código aberto para converter imagens,
PDFs, documentos, planilhas, apresentações, áudio e vídeo em lote. Ele surgiu
durante atividades de digitalização de mapas e acervos na Universidade Federal
de Alagoas (UFAL), quando enviar arquivos grandes a serviços online dificultava
a rotina e trazia preocupações de privacidade. **É um projeto pessoal e
independente**, sem vínculo ou endosso institucional da UFAL. Demonstrações e
benchmarks usam arquivos sintéticos.

## Por que usar

- **Privado e offline:** o processamento acontece no próprio computador, sem
  upload ou telemetria; depois da instalação inicial, o uso não exige rede.
- **Lotes com formatos mistos:** a fila identifica formatos, apresenta destinos
  compatíveis e informa erros por arquivo.
- **Memória controlada:** TIFFs grandes são processados em faixas ou blocos por
  demanda; os limites para arquivos e decodificadores continuam ativos.
- **Saída previsível:** originais são preservados, resultados não sobrescrevem
  arquivos existentes e formatos com perdas exibem seus avisos.

## Desempenho medido

O benchmark público converte TIFFs RGB sintéticos sem compressão para JPEG a
85. O pico de memória ficou em 77,9 MiB para 100 MP e 189,6 MiB para 1 GP.
Os resultados completos e as condições de medição estão documentados em
[`docs/desenvolvimento.md`](docs/desenvolvimento.md).

![Gráfico dos tempos e picos de memória dos benchmarks publicados](docs/benchmarks/localconvert.svg)

## Instalar e desenvolver

Use CPython 3.12 a 3.14 e [uv](https://docs.astral.sh/uv/getting-started/installation/).
Para instalar as dependências e abrir o aplicativo:

~~~powershell
uv sync --locked --no-dev --python 3.14
uv run --no-sync --offline python -m localconvert
~~~

O pacote portátil para Windows inclui o executável e as DLLs. Extraia a pasta
inteira; não requer Python nem privilégios administrativos. O binário não tem
assinatura digital. [Baixar ZIP Windows x64](https://github.com/oliverzxr/local-convert/releases/download/v1.1.0/LocalConvert-1.1.0-Windows-x64.zip) · [SHA-256](https://github.com/oliverzxr/local-convert/releases/download/v1.1.0/LocalConvert-1.1.0-Windows-x64.zip.sha256).

- [Formatos e combinações](docs/compatibilidade.md)
- [Limitações e segurança](docs/limites.md)
- [Desenvolvimento, build e benchmarks](docs/desenvolvimento.md)
- [Licenças e avisos de terceiros](THIRD_PARTY_NOTICES.md)
- [Histórico de versões](CHANGELOG.md)
- [Roadmap](ROADMAP.md)
- [Projeto em inglês](README.en.md)

## Licença

O código do LocalConvert usa a licença [MIT](LICENSE). Dependências e avisos
mantêm seus próprios termos; leia [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)
antes de redistribuir o pacote portátil.
