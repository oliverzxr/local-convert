# Limites e segurança

Leia estes limites antes de converter arquivos importantes. Derivados não
substituem os originais.

## Privacidade e arquivos

- O aplicativo processa arquivos localmente, sem upload, telemetria ou download
  de componentes durante o uso. Prefira arquivos em volumes locais. A
  sincronização por terceiros depende das configurações do sistema.
- Originais são abertos em modo somente leitura. A saída é preparada no
  destino e publicada sem sobrescrever arquivos. Em POSIX, o destino precisa
  suportar hard links para publicar o resultado. Arquivos temporários são
  removidos após falha ou cancelamento normal; um encerramento forçado pode
  deixar `.localconvert-*` no destino.
- Arquivos Office em ZIP têm limites para volume expandido, tamanho por membro
  e quantidade de membros. O conteúdo é lido diretamente, sem executar macros,
  scripts, links externos ou fórmulas.
- PDFium usa o binário padrão sem V8. Codecs nativos rodam no processo local.
- FFmpeg é executado sem shell, com protocolos e demuxers permitidos
  explicitamente, ambiente reduzido e limites de tempo, dimensões, threads e
  tamanho. Cancelar termina o processo auxiliar. Um codec nativo pode concluir
  a chamada atual antes de responder ao cancelamento.

## Imagens e TIFF

- Pillow limita entradas a **60 MP**, **32.768 pixels por lado** e **512 MiB**.
- libvips atende TIFF compatível de até **1 GP**, **100.000 pixels por lado**
  e **4 GiB**, com até **8 bits por canal**. Lê por faixas ou blocos sob demanda
  e mantém as proteções dos decodificadores.
- JPEG aceita até **65.500 pixels por lado**; WebP, **16.383**.
- Em TIFF grande, destinos diferentes de JPEG, PNG e TIFF exigem redimensionar
  para até **16 MP**.
- TIFF de saída usa BigTIFF se o raster anterior à compressão ocupa pelo menos
  **2 GiB**.
- Faixas que exigem rotação fora de ordem precisam de uma saída até **16 MP**
  ou de um TIFF em blocos.

## PDF e documentos

- A renderização de PDF aceita até **20 MP por página**, **500 páginas
  selecionadas**, **384 MiB de entrada** e **2 GiB de saída ZIP**.
- A recompactação aceita PDF de até **32 MiB** e **500 páginas selecionadas**.
  A extração de texto de PDF também aceita até **500 páginas selecionadas**.
- A exportação de documentos e apresentações para PDF aceita até **500 páginas
  de saída**, incluindo quebras de página do texto. A fonte padrão tem cobertura
  limitada. Se ela não puder preservar um caractere, o aplicativo informa o
  erro e não publica a saída. Use TXT, HTML ou DOCX, conforme o formato de origem.
- Imagens incorporadas em PDF têm limites de **20 MP por quadro**, **500
  quadros** e **96 MiB**.
- Para mapas maiores, crie primeiro um derivado de imagem redimensionado.
- Conversões de texto podem descartar layout, imagens, campos, estilos e
  objetos. Tabelas descartam estilos e tipos de célula. Apresentações descartam
  layout, imagens e animações.

## Preservação documental

Derivados podem perder metadados, georreferenciamento, resolução, transparência
e detalhes. JPEG usa compressão com perdas. Guarde os originais. Use JPEGs
derivados como cópias de acesso.

## Licenciamento

O código do LocalConvert é MIT. As dependências mantêm as próprias licenças e
avisos. FFmpeg/FFprobe são ferramentas externas fornecidas pelo usuário, com
termos que dependem do build. O extra Python opcional de HEIC/HEIF e JPEG XL
tem termos GPL e fica fora do pacote portátil. Consulte
[`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) antes de redistribuir.
