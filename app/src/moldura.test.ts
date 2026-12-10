import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const pagina = readFileSync(new URL("../index.html", import.meta.url), "utf8");
const folhaDeEstilo = readFileSync(new URL("./app.css", import.meta.url), "utf8");

/** O que está escrito na abertura e dentro de um botão da página. */
function botao(id: string): { abertura: string; dentro: string } {
  const achado = new RegExp(`<button id="${id}"([^>]*)>([\\s\\S]*?)</button>`).exec(pagina);
  assert.ok(achado, `falta o botão #${id}`);
  return { abertura: achado[1] ?? "", dentro: achado[2] ?? "" };
}

// O autor pediu símbolo no lugar do nome em "Máquina" e "Foco" (2026-11-24);
// o da lateral já era símbolo. O desenho vai na própria página, em SVG, para
// não depender de a fonte do sistema ter o caractere.
test("lateral, máquina de escrever e foco são botões de símbolo, desenhados na página", () => {
  for (const id of ["alternar-lateral", "maquina", "foco"]) {
    const { dentro } = botao(id);
    assert.match(dentro, /<svg[\s\S]*<\/svg>/, id);
    assert.equal(dentro.replace(/<svg[\s\S]*<\/svg>/, "").trim(), "", `${id}: só o símbolo, sem texto`);
    assert.match(dentro, /aria-hidden="true"/, `${id}: o desenho não é lido em voz alta`);
  }
});

test("todo botão sem texto tem nome para leitor de tela e dica para o mouse", () => {
  const botoes = [...pagina.matchAll(/<button([^>]*)>([\s\S]*?)<\/button>/g)];
  assert.ok(botoes.length > 10, `achei só ${botoes.length} botões`);
  for (const [, abertura = "", dentro = ""] of botoes) {
    // Botão de símbolo ou de ×. O botão vazio na página é o que o programa
    // preenche com texto ao rodar (as palavras de hoje), e não entra aqui.
    const deSimbolo = dentro.includes("<svg") || dentro.trim() === "×";
    if (!deSimbolo) continue;
    assert.match(abertura, /aria-label="[^"]+"/, abertura);
    assert.match(abertura, /title="[^"]+"/, abertura);
  }
});

test("a lupa da busca no livro nasce escondida: sem livro aberto ela não teria o que buscar", () => {
  assert.match(botao("abrir-busca").abertura, /\shidden(\s|$)/);
});

// O `drawSelection()` do CodeMirror desenha a seleção numa `.cm-selectionLayer`
// com `z-index` negativo em estilo inline e esconde a `::selection` nativa.
// Como `#folha .cm-content` pinta o fundo do papel (`var(--papel)`), sem
// puxar a camada de seleção para cima do papel e manter o texto (`.cm-line`)
// acima dela (e abaixo do cursor em `z-index: 150`), a seleção fica invisível
// ao arrastar o mouse ou usar o teclado.
test("a camada de seleção fica acima do papel, abaixo do texto e sem capturar cliques", () => {
  assert.match(folhaDeEstilo, /#folha\s+\.cm-content\s*\{[^}]*background:\s*var\(--papel\)/s);
  const selecao = /#folha\s+\.cm-selectionLayer\s*\{([^}]*)\}/s.exec(folhaDeEstilo);
  assert.ok(selecao, "falta regra de #folha .cm-selectionLayer para sobrepor o z-index negativo do drawSelection");
  const zSelecao = /z-index:\s*(\d+)\s*!important/.exec(selecao[1] ?? "");
  assert.ok(zSelecao, "a camada de seleção precisa de z-index positivo com !important para vencer o estilo inline do CodeMirror");
  assert.match(selecao[1] ?? "", /pointer-events:\s*none/, "a camada de seleção não pode interceptar cliques e arrastes do mouse");

  const linha = /#folha\s+\.cm-line\s*\{([^}]*)\}/s.exec(folhaDeEstilo);
  assert.ok(linha, "falta regra de #folha .cm-line para manter o texto acima da seleção");
  assert.match(linha[1] ?? "", /position:\s*relative/, "a linha precisa de position: relative para o z-index valer");
  assert.match(
    linha[1] ?? "",
    /padding-inline:[^;]*--md-novel-zoom/,
    "as margens laterais da folha ficam em .cm-line (multiplicadas pelo zoom) para a seleção multilinhas não vazar nas margens",
  );
  const zLinha = /z-index:\s*(\d+)/.exec(linha[1] ?? "");
  assert.ok(zLinha, "a linha precisa de z-index explícito acima da camada de seleção");

  const camadaSelecao = Number(zSelecao[1]);
  const camadaLinha = Number(zLinha[1]);
  assert.ok(camadaSelecao > 0, `z-index da seleção deve ser positivo: ${camadaSelecao}`);
  assert.ok(camadaLinha > camadaSelecao, `texto (z=${camadaLinha}) precisa ficar acima da seleção (z=${camadaSelecao})`);
  assert.ok(camadaLinha < 150, `texto (z=${camadaLinha}) precisa ficar abaixo do cursor do CodeMirror (z=150)`);
});
