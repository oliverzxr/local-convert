# Prototipação e revisão visual da v2.0 (prévia)

A nova interface está em desenvolvimento na branch `develop/v2.0-redesign`. As
capturas desta página usam somente arquivos sintéticos e não incluem dados
privados da UFAL.

## Composições avaliadas

As propostas completas em 1440×900 estão em [`variant-a.svg`](prototypes/v2.0/variant-a.svg)
e [`variant-b.svg`](prototypes/v2.0/variant-b.svg), com exportações PNG ao lado.
Ambas usam o símbolo Transform oficial, uma fila de arquivos, opções de saída e
uma barra inferior persistente.

A Variante A mantém a fila ampla à esquerda e configurações à direita. Foi
escolhida porque a leitura de nomes e estados é a tarefa mais recorrente e porque
as linhas compactas acomodam lotes sem criar cartões grandes. A Variante B dá
mais destaque a formatos frequentes, mas estreita a fila em 1366×768. Os
trade-offs estão detalhados em [decisões de design](design-decisions-v2.md).

## Rodadas de inspeção

1. A captura real da v1.1.0, [`v1.1.0-before.png`](screenshots/v1.1.0-before.png),
   preserva o estado anterior para comparação.
2. A inspeção ao vivo da nova janela mostrou que o aviso de formato podia tomar
   espaço no estado vazio e que um painel fixo podia cortar avisos longos.
3. O estado vazio agora não antecipa avisos sem arquivos selecionados. O painel
   de saída tem rolagem vertical, largura mínima alinhada ao seu conteúdo e
   mantém destino e controles acessíveis em telas menores.
4. As capturas finais abaixo foram revisadas em 1366×768, nos dois temas e nos
   dois idiomas. A fila continua legível e a barra inferior permanece visível.

## Capturas da aplicação

Todas as imagens são capturas do `MainWindow` real em PySide6, renderizado pelo
Qt com entradas sintéticas. O script usa Segoe UI local somente quando o plugin
Qt offscreen não encontra fontes; nenhuma fonte foi incluída no aplicativo. A
captura de processamento insere uma pausa de 0,8 s antes de iniciar a conversão
real, apenas para tornar esse estado transitório registrável. As conversões
concluídas são reais e seus tamanhos exibidos vêm dos arquivos gerados.

| Estado | Tema | Idioma |
| --- | --- | --- |
| [Fila vazia](screenshots/v2.0-empty-dark-pt.png) | Escuro | Português |
| [Fila pronta](screenshots/v2.0-queue-dark-pt.png) | Escuro | Português |
| [Conversão em andamento](screenshots/v2.0-processing-dark-pt.png) | Escuro | Português |
| [Conversão concluída](screenshots/v2.0-result-dark-pt.png) | Escuro | Português |
| [Conversão concluída](screenshots/v2.0-result-dark-en.png) | Escuro | English |
| [Conversão concluída](screenshots/v2.0-result-light-pt.png) | Claro | Português |
| [Conversão concluída](screenshots/v2.0-result-light-en.png) | Claro | English |

O script de captura pode ser repetido com:

~~~powershell
.\.venv\Scripts\python.exe scripts\capture_screenshots.py
~~~

Os arquivos de entrada e saída temporários são removidos ao final. Os screenshots
mostram a área do aplicativo, sem a moldura do sistema operacional.

## Acessibilidade e validação visual

- Campos mantêm labels e nomes acessíveis; botões têm tooltips e foco visível.
- Seleção de linhas, `Delete`, `Ctrl+O`, `Tab`, menus e idiomas são cobertos por
  testes de interface.
- Cores de texto, estados e foco usam tokens semânticos nos dois temas.
- A geometria do workspace é exercitada em 980×640 e 1366×768; a fila longa
  exercita a barra de rolagem.
- Esta rodada não recebeu uma revisão nativa de DPI a 125%/150%. A confirmação
  final da moldura, ícone da barra de tarefas e comportamento em escalas de DPI
  diferentes ainda requer homologação em uma sessão gráfica real.
