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
- [ ] Fazer homologação visual e funcional final pelo mantenedor.
- [ ] Executar o CI Windows/Linux após eventual autorização para publicação.
- [ ] Decidir a data e os critérios de estabilidade antes de criar uma release.

As pendências de homologação e CI são gates de manutenção; não alteram o escopo
visual aprovado. A v1.1.0 segue como última versão publicada até que uma release
seja autorizada.
