# Design system da v2.0 (prévia)

Tokens e decisões visuais para a interface em desenvolvimento. Os tokens estão
implementados em `src/localconvert/theme.py` e foram revisados após a inspeção
visual. Esta prévia não é uma versão publicada ou estável.

## Cor

| Token | Escuro | Claro | Uso |
| --- | --- | --- | --- |
| `canvas` | `#101012` | `#F6F6F8` | Fundo da janela |
| `surface` | `#1D1D21` | `#FFFFFF` | Painel de trabalho |
| `raised` | `#25252A` | `#F0EFF4` | Controles e hover |
| `border` | `#303036` | `#D8D7DF` | Divisores e contornos |
| `text` | `#F4F4F5` | `#19191E` | Texto principal |
| `muted` | `#A4A3AE` | `#62616B` | Texto auxiliar e rótulos |
| `accent` | `#A99AF8` | `#6556C8` | Ação primária, foco e marca |
| `success` | `#8AC7A2` | `#247547` | Resultado concluído |
| `warning` | `#E5BD79` | `#8C610D` | Avisos de conversão |
| `danger` | `#E4868F` | `#B42332` | Falha e cancelamento |

A identidade fica em grafite, branco e violeta suave; verde, âmbar e vermelho
aparecem apenas para estados semânticos. Botões violetas usam texto escuro para
manter contraste. O tema escuro é o padrão visual; o claro usa superfícies
neutras e bordas discretas em vez de inverter somente o fundo.

As cores ficam em `THEMES`, organizadas por tema e intenção (`canvas`, `surface`,
`text`, `muted`, estados e assim por diante); componentes não definem cores
isoladas.

## Tipografia

Usar a família de interface do sistema, priorizando Segoe UI Variable no
Windows, Segoe UI como alternativa e a fonte sans-serif padrão do Qt em Linux.
Não embarcar fontes neste ciclo: a estratégia evita peso de pacote, verificações
adicionais de licença e diferença entre fontes de sistema. Títulos usam peso
semibold e labels usam medium. Os tamanhos tipográficos ficam em `TYPE_SIZE`.

## Espaçamento, bordas e densidade

- Escala de espaçamento: 4, 8, 12, 16, 20, 24 e 32 px (`SPACING`).
- Painéis: raio de 9 px; controles: 6 px; área de soltar: 8 px; detalhes:
  4 px; barra de progresso: 2 px (`RADII`).
- Linhas de arquivo alvo: 44–52 px, com nome e destino em hierarquia clara.
- Divisores usam um único token de borda; evitar sombras e painéis dentro de
  painéis sem função.
- Janela mantém a fila legível e permite redimensionamento. Não esconder opções
  essenciais atrás de decoração ou etapas extras.

## Marca e iconografia

O símbolo Transform combina duas formas angulares que cruzam e mudam de direção.
Ele não usa folha/documento nem anel de setas. O SVG mestre permite variantes
colorida e monocromática; PNG e ICO são exportações do mesmo desenho.

Ícones de categoria e ações são vetores geométricos desenhados localmente em Qt,
sem dependência de pacote de ícones ou fontes de glifos. Eles distinguem imagem,
PDF, texto, tabela, apresentação, áudio e vídeo com traço e área óptica
consistentes em 16–20 px. Os controles numéricos usam pequenas setas rasterizadas
de 8×6 px, geradas localmente e coloridas conforme o tema.

## Componentes e estados

- Botões: normal, hover, pressed, disabled e foco de teclado visível.
- Campos e combos: contraste de borda consistente; foco não depende apenas de
  cor muito próxima ao fundo.
- Fila: vazia, carregando, pronta, selecionada, convertendo, concluída, com
  avisos, falha e cancelamento.
- Progresso: estado global e por arquivo onde os dados atuais permitem; não
  estimar taxa ou tempo restante sem medições disponíveis.
- Toast/dialog: mensagem sucinta, ação clara e navegação por teclado.
- Temas: tokens semânticos são aplicados por QPalette/QSS; interações preservam
  foco perceptível nos dois temas.

## Layout de referência

```text
┌ marca / privacidade local / idioma / preferências ───────────────────┐
│ Preparar conversão                                                   │
│ ┌ fila e área de soltar (ampla) ───────────┐ ┌ saída contextual ───┐ │
│ │ arquivo · formato · tamanho · estado     │ │ formato e opções     │ │
│ │                                          │ │ avançadas e destino  │ │
│ └──────────────────────────────────────────┘ └──────────────────────┘ │
├ resumo e progresso ─────────────────────────── [Converter lote] ────┤
└─────────────────────────────────────────────────────────────────────┘
```
