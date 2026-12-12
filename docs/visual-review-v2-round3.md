# Revisão visual e funcional da v2.0 — rodada 3

O conteúdo desta branch continua em desenvolvimento e não é uma release
estável. As capturas foram feitas da janela PySide6 real, com arquivos
sintéticos, em 1366×768. Nenhum documento privado foi usado. As imagens de
homologação anexadas à solicitação não estavam disponíveis neste contexto; a
reprodução textual do bug foi executada.

## Causa raiz da busca

O campo permanente estava conectado a `_update_formats`. A cada caractere, essa
rotina limpava e reconstruía o próprio `QComboBox`, aplicando o termo de busca
à lista de formatos confirmados. Ao digitar `S` para um JPG, nenhum destino era
adicionado; o índice atual passava a `-1`, disparava `currentIndexChanged` e
`_update_settings` tratava o lote como incompatível. O mesmo caminho ocultava as
opções de qualidade e desabilitava o campo sem resultados, impedindo continuar
a digitação ou limpar a busca. A troca de categoria reconstruía o modelo e
restaurava o controle.

O modelo também usava `QComboBox.insertSeparator`. O separador virava uma linha
sem dados de destino no modelo Qt e ocupava uma faixa escura vazia no popup.

A busca agora filtra uma lista temporária dentro do popup. O `QComboBox` mantém
somente destinos compatíveis e a seleção confirmada; digitar, não obter
resultados e limpar a consulta não aciona a lógica de conversão. Cabeçalhos de
grupo não são selecionáveis e não são inseridas linhas de separador no modelo.
O popup permite buscar por JPG ou JPEG, limpar pelo botão X, navegar por teclado,
fechar com Escape ou clique externo, rolar resultados extensos e se reposicionar
abaixo do controle, respeitando os limites da tela.

## Ajustes desta rodada

- A fila vazia contém um conjunto central de importação e estados de saída sem
  seleção arbitrária. A explicação técnica de codecs fica em “Formatos
  suportados”.
- A toolbar nomeia Adicionar arquivos, Adicionar pasta, Remover seleção e
  Limpar fila; a limpeza tem aparência destrutiva distinta.
- A largura da coluna de arquivo fica contida e o cabeçalho da tabela usa a
  largura disponível. O painel de saída usa uma largura adaptável e mantém as
  opções avançadas recolhíveis.
- Preferências agora ficam em uma janela com abas Geral, Aparência, Conversão,
  Formatos e componentes e Sobre. A pasta de saída é lembrada somente quando o
  usuário ativa essa opção; o padrão JPEG continua 85 e é independente dos
  presets dos outros encoders.
- A contagem usa singular/plural localizado. Durante uma conversão, são
  informados os arquivos concluídos e o tempo decorrido real; ao terminar, a
  interface mostra os bytes originais/de saída e a diferença observada.

## Decisão sobre estimativas

O aplicativo informa o tamanho original total antes da conversão e deixa claro
que a previsão de saída está indisponível. O motor atual publica resultados
quando cada arquivo termina, sem eventos de início por arquivo ou progresso
interno do encoder. Além disso, o tamanho final varia com conteúdo, formato,
encoder e configurações. Uma amostra ou prévia teria custo próprio e precisaria
de validação por rota. Não foram usados multiplicadores ou ETA presumidos e os
originais permanecem intactos.

O roadmap registra pesquisa futura para intervalos de tamanho e ETA. A interface
não identifica um arquivo ativo enquanto o worker não fornecer esse dado.

## Capturas da aplicação

Todas as imagens abaixo foram geradas em execução local usando o script
[`capture_screenshots.py`](../scripts/capture_screenshots.py). Os exemplos usam
mapas e gráficos geométricos gerados pelo próprio script.

| Estado | Escuro, português | Claro, inglês |
| --- | --- | --- |
| Vazio | ![Fila vazia, tema escuro, português](screenshots/v2.0-r3-empty-dark-pt.png) | ![Fila vazia, tema claro, inglês](screenshots/v2.0-r3-empty-light-en.png) |
| Fila pronta | ![Fila pronta, tema escuro, português](screenshots/v2.0-r3-queue-dark-pt.png) | ![Fila pronta, tema claro, inglês](screenshots/v2.0-r3-queue-light-en.png) |
| Popup de formatos | ![Grupos do seletor, tema escuro, português](screenshots/v2.0-r3-search-groups-dark-pt.png) | ![Busca sem resultados, tema claro, inglês](screenshots/v2.0-r3-search-empty-light-en.png) |
| Processando | ![Conversão em andamento, tema escuro, português](screenshots/v2.0-r3-processing-dark-pt.png) | ![Conversion in progress, light theme, English](screenshots/v2.0-r3-processing-light-en.png) |
| Resultado | ![Resultado, tema escuro, português](screenshots/v2.0-r3-result-dark-pt.png) | ![Conversion result, light theme, English](screenshots/v2.0-r3-result-light-en.png) |
| Preferências | ![Sobre, tema escuro, português](screenshots/v2.0-r3-preferences-dark-pt.png) | ![About, light theme, English](screenshots/v2.0-r3-preferences-light-en.png) |

Busca sem resultados (tema escuro, português):

![Popup compacto sem formatos correspondentes](screenshots/v2.0-r3-search-empty-dark-pt.png)

## Validação

Os testes da busca cobrem o caso `JPG → Imagens → S`, resultado e ausência de
resultado, continuidade de digitação, limpeza por teclado e X, preservação do
formato/qualidade/compatibilidade, alias JPG/JPEG, grupos sem linhas vazias,
seleção por teclado, Escape e clique externo. Também há cobertura para
alternância repetida de tema e idioma, preferências, fila extensa, pluralização,
qualidade, conversão real e cancelamento.

Validações executadas no checkout `2.0.0.dev5`:

- `pytest`: **104 aprovados, 17 ignorados** por dependências opcionais; nenhum
  teste ignorado foi contado como aprovado.
- `ruff check --no-cache .`: aprovado.
- `ruff format --check --no-cache .`: aprovado; 45 arquivos já formatados.
- `git diff --check`: aprovado; Git somente avisou que dois arquivos LF serão
  normalizados para CRLF no próximo checkout.
- Smoke test do módulo fonte: aprovado.
- Smoke test do executável do bundle, a partir da raiz do repositório: aprovado.
- Smoke test do executável do bundle a partir de outro diretório de trabalho:
  aprovado (código de saída 0).
- Smoke test do executável após extração do ZIP e iniciado de outro diretório:
  aprovado (código de saída 0).
- Integridade do ZIP verificada pelo SHA-256: `f0f725e4d0779740fbd5b311a805d7888a160ab428f24ca8277583240e639c02`.
- Bundle contém os assets SVG, PNG e ICO e
  `pypdfium2_raw/version.json`.

O pacote `2.0.0.dev5` tem 73.031.497 bytes e seu executável tem 10.233.736
bytes. Em relação ao artefato `dev3` preservado no checkout, são 18.664 bytes
(cerca de 0,03%) a mais no ZIP e 18.586 bytes (cerca de 0,18%) no executável.
Não foi feita uma comparação de velocidade ou memória nesta rodada.

O executável portátil foi iniciado e a janela real foi observada. As capturas
documentadas foram feitas da aplicação PySide6 real com entradas sintéticas.
O fluxo de interface com seletor de arquivos não pôde ser concluído por
automação interativa confiável neste ambiente; conversões reais, busca,
cancelamento e estados da interface foram validados pela suíte e pelas
capturas. A homologação manual do fluxo completo no executável permanece
recomendada. Não foram testadas escalas de DPI ou resoluções adicionais além
de 1366×768.

O diretório `build/windows-dist-2.0.0.dev4` foi preservado porque um arquivo
interno possui ACL somente de leitura e execução para o sandbox. Nenhuma
permissão foi alterada. O build `dev5` foi produzido em destino versionado e
isolado, sem sobrescrever `dev3` ou `dev4`.
