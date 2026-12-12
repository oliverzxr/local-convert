# Roadmap

## v2.0 — redesign completo da interface

O redesign está em desenvolvimento na branch local `develop/v2.0-redesign`.
Esta branch não é uma release estável e não foi publicada.

### Direção aprovada

- Preservar o nome LocalConvert e usar o símbolo Transform fornecido como
  geometria oficial da marca.
- Usar grafite, branco e violeta suave, com aparências clara e escura.
- Manter Python, PySide6 e o motor de conversão existente.
- Não introduzir telemetria nem dependências visuais pesadas.

### Trabalho nesta branch

- [x] Pesquisar padrões em aplicativos desktop contemporâneos e registrar as
  referências consultadas.
- [x] Explorar duas composições de tela e documentar a escolha da fila ampla.
- [x] Implementar workspace, fila, configurações contextuais, barra de ações,
  temas, idioma e estados de foco.
- [x] Exportar a identidade em SVG, PNG e ICO, incluindo revisão dos tamanhos
  pequenos.
- [x] Organizar documentação e capturas da aplicação com arquivos sintéticos.
- [x] Isolar o build portátil e verificar os recursos empacotados.
- [x] Separar busca do modelo de saída, reorganizar preferências e corrigir
  pluralização e feedback de tempo.
- [x] Documentar a indisponibilidade de estimativa prévia confiável sem amostrar
  e recodificar entradas.
- [x] Corrigir abertura de Configurações após alternância de idioma e tema,
  reinício, importação e conversão; validar destinos, controles PNG/TIFF e
  licenças incluídas no pacote.
- [ ] Fazer homologação visual e funcional final pelo mantenedor.
- [ ] Executar o CI Windows/Linux após eventual autorização para publicação.
- [ ] Decidir a data e os critérios de estabilidade antes de criar uma release.

As pendências de homologação e CI são gates de manutenção; não alteram o escopo
visual aprovado. A v1.1.0 segue como última versão publicada até que uma release
seja autorizada.

## Ideias futuras (fora do escopo da primeira v2.0)

- **CLI:** avaliar uma interface de linha de comando que reutilize o mesmo
  registro de rotas, opções, limites de segurança e motor de conversão. Não
  duplicar lógica nem acrescentar serviços externos.
- **Estimativa de tamanho:** pesquisar intervalos por formato e configuração,
  usando amostragem limitada ou prévia sob demanda somente após validar custo,
  cancelamento, memória e precisão por encoder. Até então, a interface mostra
  tamanhos reais após concluir, sem anunciar a estimativa indisponível.
- **ETA:** avaliar após coletar progresso observável e medições suficientes por
  formato; não estimar tempo restante antes disso. O worker já identifica o
  arquivo ativo e a quantidade processada.
