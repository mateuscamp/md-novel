# 0004 — Livros e projetos, com abas e sessões por janela

Status: Aceito — pedido e autorização do autor em 2026-12-12.

## Contexto e drivers

O autor quer escrever o livro em um monitor e consultar o material de apoio
em outro, com a organização em pastas e abas das imagens fornecidas.

| Driver | Origem | Medida |
|---|---|---|
| ★ Integridade | manuscrito como ativo, AGENTS.md | zero sobrescritas de mudanças externas nos testes de duas sessões |
| Navegação | Livro ignora subpastas; Projeto entende a árvore | a mesma pasta produz uma lista plana ou documentos aninhados conforme o modo |
| Independência | apoio aberto no segundo monitor | duas janelas editam e fecham sem trocar o documento da outra |
| Continuidade | documentos em abas | alternar preserva seleção e desfazer; fechar salva antes |

## Decisão

Manter o único aplicativo e os crates atuais. O workspace é dono dos arquivos;
o adaptador mantém uma Sessao por janela. Livro continua plano. Projeto enumera
Markdown e pastas internas em `workspace::projeto`, sem seguir links nem entrar
em pastas ocultas (incluindo `.obsidian` e `.git`). A página recebe identificadores
relativos enumerados pelo Rust; nomes novos continuam validados no workspace.
O mesmo leitor e gravador de Markdown preserva BOM, finais de linha e conflitos.

As duas modalidades usam abas. A interface guarda um EditorState por aba, salva
antes de trocar e relê do disco ao voltar; só reaproveita o estado se o conteúdo
continua igual. Conflito impede a troca e o fechamento da aba. Trocar de pasta
ou modo salva e encerra as abas da pasta anterior. Cada modo tem seu histórico
separado, fora dos manuscritos; livros existentes continuam em `livros.txt`.

“Nova janela” cria outra janela do mesmo processo, com sessão e fechamento
independentes. O acesso às sessões serializa as gravações entre janelas. As
capacidades existentes também valem para `janela-*`; não se acrescenta acesso
da página ao disco. Projetos usam o estilo padrão do editor; exportação e painel
de estilo continuam operações de Livro.

## Alternativas e consequências

Dois processos com o mesmo perfil WebKit complicariam o compartilhamento do
armazenamento e as gravações simultâneas. Janelas no mesmo processo custam um
registro de sessões e a propagação da identidade da janela aos comandos.
Generalizar Livro para sempre recursivo incluiria material de apoio na exportação:
o modo precisa ser explícito. Abas retêm estados em memória enquanto abertas;
ao fechar, esse histórico de desfazer é descartado. A árvore é lida do disco ao
abrir/atualizar a pasta; não há observador automático de arquivos nesta decisão.

## Governança

`make check`: testes de modos, caminhos aninhados, links, formato e conflito no
workspace; isolamento das sessões no adaptador; abas e árvore em funções puras
na interface. Os testes funcionais cobrem árvore, abas, troca de modo e duas
janelas em display virtual. Capturas são inspecionadas a cada mudança visual.
Testes novos devem reprovar antes da implementação; as restrições novas também
devem reprovar com seu mecanismo removido. A limitação preexistente de alteração
por um programa externo entre a conferência e o rename continua valendo.
