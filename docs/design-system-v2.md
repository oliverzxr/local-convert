# Design system do LocalConvert v2.0

Tokens e decisões visuais da interface publicada na v2.0. Estão implementados
em `src/localconvert/theme.py` e foram verificados nos temas e escalas usados
na homologação.

## Cor

| Token | Escuro | Claro | Uso |
| --- | --- | --- | --- |
| `canvas` | `#101012` | `#E8E8EE` | Fundo da janela |
| `surface` | `#1D1D21` | `#F4F4F7` | Painel de trabalho |
| `raised` | `#25252A` | `#E2E2E9` | Controles e hover |
| `input` | `#16161A` | `#E8E8EF` | Campos de entrada |
| `border` | `#303036` | `#D2D2DD` | Divisores e contornos |
| `text` | `#F4F4F5` | `#19191E` | Texto principal |
| `muted` | `#A4A3AE` | `#62616B` | Texto auxiliar e rótulos |
| `accent` | `#A99AF8` | `#6556C8` | Ação primária, foco e marca |
| `link` | `#B9AEFC` | `#5A45B6` | Links com contraste adequado |
| `link_hover` | `#D1C8FF` | `#4E3B9E` | Hover dos links |
| `success` | `#8AC7A2` | `#247547` | Resultado concluído |
| `warning` | `#E5BD79` | `#8C610D` | Avisos de conversão |
| `danger` | `#E4868F` | `#B42332` | Falha e cancelamento |

A identidade fica em grafite, branco e violeta suave; verde, âmbar e vermelho
aparecem apenas para estados semânticos. Botões violetas usam texto escuro para
manter contraste. O tema escuro é o padrão visual; o claro usa superfícies
neutras e bordas discretas em vez de inverter somente o fundo.

As cores ficam em `THEMES`, organizadas por tema e intenção (`canvas`, `surface`,
`input`, `text`, `muted`, estados e assim por diante); componentes não definem
cores isoladas.

## Tipografia

Usar a família de interface do sistema, priorizando Segoe UI Variable no
Windows, Segoe UI como alternativa e a fonte sans-serif padrão do Qt em Linux.
Não embarcar fontes neste ciclo: a estratégia evita peso de pacote, verificações
adicionais de licença e diferença entre fontes de sistema. Títulos usam peso
semibold e labels usam medium. Os tamanhos tipográficos ficam em `TYPE_SIZE`.

## Espaçamento, bordas e densidade

- Escala de espaçamento: 4, 8, 12, 16, 20, 24 e 32 px (`SPACING`).
- Painéis: raio de 10 px; controles: 7 px; área de soltar: 10 px; detalhes:
  4 px; barra de progresso: 3 px (`RADII`).
- Linhas de arquivo: 40 px, com nome e destino em hierarquia clara.
- Divisores usam um único token de borda; evitar sombras e painéis dentro de
  painéis sem função.
- Janela mantém a fila legível e permite redimensionamento. Não esconder opções
  essenciais atrás de decoração ou etapas extras.

## Marca e iconografia

O símbolo Transform combina duas formas angulares que cruzam e mudam de direção.
Ele não usa folha/documento nem anel de setas. O SVG mestre permite variantes
colorida e monocromática; PNG e ICO são exportações do mesmo desenho.

Ícones de interface são SVGs Lucide 1.90.0, licenciados conforme
`licenses/lucide-ISC.txt` e `THIRD_PARTY_NOTICES.md`. Os arquivos são distribuídos
no pacote e coloridos na renderização Qt de acordo com os tokens do tema. Os
controles combinados usam um chevron SVG próprio do conjunto; demais controles
mantêm o indicador nativo de Qt. A marca Transform é independente do conjunto de
ícones e mantém seus mestres oficiais.

## Preferências e seletores

O botão único abre uma janela de preferências com seções Geral, Aparência,
Conversão, Formatos e componentes e Sobre. Idioma, aparência, qualidade JPEG
padrão e a pasta de saída opcional são persistidos localmente. Os seletores de
categoria e formato mantêm o estilo Qt ativo, recebem chevrons SVG Lucide e
reposicionam os popups em relação ao controle; eles abrem abaixo quando há
espaço, sobem ou ficam limitados à área útil da tela nos demais casos. A busca
de formato aparece dentro do popup e altera apenas os itens apresentados, sem
reconstruir o modelo confirmado. Os destinos continuam vindo da matriz de
compatibilidade existente e os cabeçalhos de grupo não são selecionáveis.

A fila vazia apresenta um conjunto curto de instruções para arrastar, selecionar
arquivos ou adicionar uma pasta; o acesso a formatos suportados abre a seção
contextual de componentes. Categoria, formato e progresso permanecem sem
seleção até importar arquivos. O controle de qualidade combina slider e entrada
numérica; os presets 70, 85 e 95 ficam disponíveis somente para JPEG. Os demais
formatos preservam os parâmetros próprios de seus encoders.

## Componentes e estados

- Botões: normal, hover, pressed, disabled e foco de teclado visível.
- Campos e combos: contraste de borda consistente; foco não depende apenas de
  cor muito próxima ao fundo.
- Fila: vazia, carregando, pronta, selecionada, convertendo, concluída, com
  avisos, falha e cancelamento.
- Progresso: quantidade concluída e tempo decorrido medidos. Não há arquivo
  ativo, progresso interno de encoder nem ETA expostos pelo worker atual.
- Tamanho estimado de saída: indisponível até a conversão. Não se prevê tamanho
  por multiplicadores; uma amostragem confiável exigiria outra camada de cálculo
  e validação por rota.
- A janela de preferências inclui Sobre com logo, versão do pacote, privacidade,
  desenvolvedor, link para o perfil pessoal, botões para o repositório e a
  licença MIT local, além do visualizador de licenças de terceiros.
- Temas: tokens semânticos são aplicados por QPalette/QSS; interações preservam
  foco perceptível nos dois temas.

## Layout de referência

```text
┌ marca / privacidade local / preferências ────────────────────────────┐
│ ┌ fila e área de soltar (ampla) ───────────┐ ┌ saída contextual ───┐ │
│ │ arquivo · formato · tamanho · estado     │ │ formato e opções     │ │
│ │                                          │ │ avançadas e destino  │ │
│ └──────────────────────────────────────────┘ └──────────────────────┘ │
├ resumo e progresso ─────────────────────────── [Converter lote] ────┤
└─────────────────────────────────────────────────────────────────────┘
```
