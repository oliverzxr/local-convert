# Homologação técnica e visual — rodada 4 (v2.0.0.dev9)

Esta é uma prévia local, não estável e não publicada da branch
`develop/v2.0-redesign`. A marca Transform, o motor de conversão e a matriz de
compatibilidade foram preservados. As demonstrações abaixo usam somente
imagens sintéticas.

## Causa raiz de Settings

O botão de configurações estava conectado diretamente a
`MainWindow._show_preferences(section_name="general")`. O sinal Qt
`clicked(bool)` também envia o estado marcado. O `False` era recebido como
`section_name`; em seguida, `PreferencesDialog` tentava localizar esse booleano
na lista de seções e disparava `ValueError` antes de mostrar a janela. Como a
exceção ocorria dentro do callback Qt, o clique parecia não fazer nada. Isso
explica por que idioma persistido, reinicialização e importação apenas
antecediam o sintoma: não havia recurso faltando, referência Qt destruída nem
falha de `QSettings`.

A conexão agora usa um adaptador que descarta o booleano do sinal. O teste de
regressão abre e fecha o diálogo repetidamente em inglês/português e nos temas
claro/escuro, preserva arquivos e destino, executa uma conversão, cria outra
janela (simulando reinicialização) e repete as aberturas. A abertura com erro
também é registrada com traceback, em vez de falhar silenciosamente.

O executável empacotado dev6, que já continha essa correção, foi aberto no
Windows: clicar em Settings mostrou a janela de preferências. A inspeção
interativa foi interrompida por Escape durante a etapa de fechar e repetir o
clique; por isso, a rodada repetida foi comprovada pela regressão automatizada,
não por uma sequência manual completa no executável. O dev9 foi verificado
separadamente por smoke test do pacote.

## Ajustes finais desta rodada

- Reduz a janela de preferências para seções curtas e ajusta sua altura às
  seções mais extensas; os detalhes de formatos e componentes opcionais ficam
  em uma área rolável.
- Reformula avisos de metadados, quadros animados, perfis de cor,
  georreferenciamento e transparência como possibilidades condicionais quando
  a propriedade não é conhecida antes de converter. Por exemplo, uma imagem
  estática sem canal alfa não recebe mais a afirmação de que a transparência
  foi removida.
- Torna robusta a mensagem alternativa do visualizador interno caso um aviso
  empacotado não possa ser lido.
- Não adiciona dependências, codecs, telemetria nem opções ao motor de
  conversão. `jobs.py` e `registry.py` só integram a escolha do destino à fila.

## Capturas reais

As imagens foram capturadas de janelas PySide6 reais a 1366 × 768. O roteiro
gera arquivos sintéticos, configura os dois idiomas e temas e registra os
estados vazios, fila, busca, opções de formatos, processamento, conclusão,
detalhes, cinco seções de preferências e licenças. A barra de título e janela
do executável empacotado foi inspecionada separadamente.

| Estado | Escuro, Português | Claro, English |
| --- | --- | --- |
| Fila e destino | ![Fila no tema escuro em português](screenshots/v2.0-r4-final-queue-dark-pt.png) | ![Fila no tema claro em inglês](screenshots/v2.0-r4-final-queue-light-en.png) |
| Opções PNG | ![Compressão PNG](screenshots/v2.0-r4-final-compression-png-dark-pt.png) | ![PNG no tema claro](screenshots/v2.0-r4-final-compression-png-light-en.png) |
| Preferências gerais | ![Preferências gerais](screenshots/v2.0-r4-final-preferences-general-dark-pt.png) | ![Aparência](screenshots/v2.0-r4-final-preferences-appearance-light-en.png) |
| Componentes e licenças | ![Formatos e componentes](screenshots/v2.0-r4-final-preferences-components-dark-pt.png) | ![Licenças de terceiros](screenshots/v2.0-r4-final-licenses-light-en.png) |
| Conclusão | ![Resultado de conversão](screenshots/v2.0-r4-final-result-dark-pt.png) | ![Resultado em inglês](screenshots/v2.0-r4-final-result-light-en.png) |

Comparação com a captura antes do redesign: [v1.1.0](screenshots/v1.1.0-before.png)
e [v2.0 dev9](screenshots/v2.0-r4-final-queue-dark-pt.png). As outras
combinações de idioma, tema e estado estão em [`screenshots/`](screenshots/).

## Validações executadas

- `pytest -q -rs`: **109 aprovados, 17 ignorados, código de saída 0**. Dos
  ignorados, 16 dependem de FFmpeg/FFprobe opcionais ausentes neste ambiente; o
  outro requer privilégios para criar links simbólicos no Windows. Ignorados
  não foram contados como aprovados.
- `ruff check .`: aprovado.
- `ruff format --check .`: 46 arquivos já formatados.
- `git diff --check`: aprovado. O Git exibiu apenas um aviso de conversão de
  fim de linha em `ROADMAP.md`.
- Build portátil Windows x64 realizado em Windows 11, CPython 3.14.6 e
  PyInstaller 6.22.3, em `build/windows-dist-2.0.0.dev9/`. O diretório e o ZIP
  são separados por versão; dev5 a dev8 foram preservados.
- `LocalConvert.exe --smoke-test`: código 0 no diretório do repositório, em um
  diretório temporário e em outro diretório de trabalho. O mesmo teste passou
  após extrair o ZIP, executado de fora da pasta extraída. O smoke test exercita
  os formatos raster disponíveis, TIFF sintético grande, PDF, texto e planilha.
- O checksum SHA-256 do ZIP foi recalculado e comparado com o arquivo `.sha256`.
  O pacote contém `pypdfium2_raw/version.json`, recursos de marca/Lucide,
  `LICENSE`, `THIRD_PARTY_NOTICES.md` e 99 arquivos de licença/notificação de
  dependências.
- SHA-256: `64b1cdae4d480b9b3423582b6c52d34f7ef9836478ad45a3eb8d8f1e21de5041`.
- Tamanho do EXE: dev5 **10.233.736 bytes**; dev9 **10.247.395 bytes**
  (+13.659 bytes, cerca de 0,13%). ZIP: dev5 **73.031.497 bytes**; dev9
  **73.047.552 bytes** (+16.055 bytes, cerca de 0,02%). Não foi feita nova
  medição comparável de tempo de inicialização ou memória nesta rodada.

## Limites da homologação

As conversões do smoke test usam conteúdo sintético. Os testes com FFmpeg e
FFprobe ficaram ignorados porque as ferramentas opcionais não estão disponíveis
neste ambiente; a integração de áudio/vídeo deve ser validada manualmente com
essas ferramentas instaladas. Não foram executados ensaios separados de DPI a
100%, 125% e 150%, nem uma medição de desempenho/memória com metodologia de
benchmark. A interface foi capturada a 1366 × 768, e os testes Qt cobrem
redimensionamento, foco, teclado, popups e fechamento por Escape/clique externo.

Nenhum `push`, `merge`, tag ou publicação foi feito. A branch e as mudanças locais
continuam sujeitas à homologação final.
