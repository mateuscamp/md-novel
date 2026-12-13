# Validação — Livro, Projeto, abas e janelas

Data: 2026-12-12. Implementação local, sem commit ou publicação.
Base: `20d54b587d211b35669bbba3bc796dd085f4efd0`.

Snapshot revisado: SHA-256
`3e9ee284b84c463df8e460168227b74eaa42f27db823766d5bc33e6bb2f7821a`.
Calculado sobre os arquivos modificados e novos, ordenados pelo caminho,
concatenando `caminho + NUL + conteúdo + NUL`; exclui este relatório.

## Review e auditoria

Aplicadas, nesta ordem, as skills code-review e code-audit ao diff local,
incluindo arquivos novos, testes, capacidades, documentação e roteiro funcional.
A decisão estrutural está no ADR 0004, conforme arquitetura-ai-first.
A leitura de segurança considerou o manuscrito como ativo e arquivos/pastas
externos como entrada: identidades enumeradas no Rust, recusa de links no
projeto, gravação pelo workspace e conflito entre versões do mesmo arquivo.
Não há dependência nova, acesso a credenciais ou relaxamento do CSP.

A review identificou e corrigiu:

- Evento de fechamento enviado a todas as janelas. Agora usa `emit_to` com
  a identidade da janela; a passada 18 exige que a janela principal continue aberta.
- Cursor invisível após a primeira abertura, observado na passada 1. A
  disponibilidade do editor ficou a cargo do compartimento do CodeMirror,
  com foco restaurado ao terminar a navegação.
- Fechar uma aba e falhar ao ler a próxima podia deixar o texto da aba fechada
  na tela. A interface limpa o documento encerrado antes de tentar o seguinte.
- Busca linear repetida ao desenhar cada documento da árvore. Um mapa por nome
  evita esse custo quadrático.

A auditoria conferiu essas correções e executou mutações em uma cópia
descartável em `/tmp`, sem modificar o código do workspace principal.
Sem bloqueadores observados no escopo verificado. A execução gráfica foi
verificada no Linux; o macOS não foi executado nesta sessão.

## Evidência de vermelho

| Comando/caso | Falha observada antes da implementação ou com mecanismo removido |
| --- | --- |
| `cargo test -p workspace --test projetos` — árvore | Lista obtida `["01.md"]`, esperados também os documentos aninhados |
| Mesmo alvo — criar documento | Obtido `Nota.md`, esperado `Apoio/Nota.md` |
| Sessao — modo Projeto | Obtido `Livro`, esperado `Projeto` |
| Janelas — sessões compartilhadas deliberadamente na cópia | Obtido `Projeto` na janela do livro; segunda gravação retornou `Gravado` em vez de conflito |
| Workspace — retirada da reconferência do caminho antes de salvar, na cópia | `assertion failed: nota.salvar("alterado").is_err()` |
| `node app/src/navegacao.test.ts` — esqueleto sem exclusão, na cópia | `true !== false`: segunda navegação executou durante a primeira |
| Abas — esqueleto inicial | Estado da aba ausente, aba atual nula e árvore diferente da esperada |
| Atalhos — nova janela | Obtido `null`, esperado `nova-janela` |
| Passada funcional 18 contra o executável anterior | `FALHOU: passada 18: árvore e abas não completaram o roteiro` |

As mutações de isolamento das janelas, reconferência de links e exclusão de
navegação foram repetidas na auditoria e falharam por asserção. Os mesmos
testes passaram com os mecanismos restaurados. Todos os dados eram sintéticos.

## Verificação da versão final

- `make check`: aprovado (tipos, testes e build da interface; fmt, clippy e
  testes Rust).
- `cargo tauri build --debug --no-bundle`: aprovado, executado após os testes
  Rust, pois estes também produzem um executável sem os recursos embarcados.
- `python3 -I -B app/teste_funcional.py target/debug/md-novel-app
  /tmp/md-novel-final.png`: aprovado nas 18 passadas, em display virtual.
  Capturas de Livro, Projeto, tema escuro e modo foco inspecionadas.

Os testes cobrem Livro plano, Projeto recursivo, pastas vazias, homônimos,
criação e renomeação aninhadas, BOM/CRLF, links, conflitos, cursor/desfazer nas
abas, fechamento da última aba, históricos separados e uma segunda janela
que edita, salva e fecha sem alterar a primeira. Exportação e estilo continuam
restritos a Livro. A árvore é atualizada pelo botão; não há observador automático.

Uma rodada gráfica foi interrompida porque a execução concorrente de testes
Rust substituiu seu executável; foi recompilado antes de repetir a suíte.
O risco preexistente de um programa externo alterar o arquivo entre a
conferência e a publicação não é eliminado por estas mudanças (ADR 0004).
