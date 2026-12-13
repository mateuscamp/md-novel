import assert from "node:assert/strict";
import { test } from "node:test";
import { Abas, arvoreVisivel, rotuloDaAba } from "./abas.ts";

test("abas de arquivos homônimos incluem a pasta para distingui-los", () => {
  assert.equal(rotuloDaAba("Pesquisa/nota.md", ["Pesquisa/nota.md"]), "nota");
  assert.equal(rotuloDaAba("Pesquisa/nota.md", ["Pesquisa/nota.md", "Revisão/nota.md"]), "nota · Pesquisa");
});

test("abas preservam estados independentes e não duplicam o mesmo documento", () => {
  const abas = new Abas<{ texto: string; cursor: number }>();
  const primeira = { texto: "primeiro", cursor: 5 };
  abas.abrir("01.md", primeira);
  abas.abrir("Apoio/nota.md", { texto: "apoio", cursor: 2 });
  assert.equal(abas.estados.get("01.md"), primeira);
  abas.abrir("01.md", primeira);
  assert.deepEqual([...abas.estados.keys()], ["01.md", "Apoio/nota.md"]);
  abas.renomear("01.md", "Início.md");
  assert.equal(abas.atual, "Início.md");
  assert.equal(abas.estados.get("Início.md"), primeira);
  assert.equal(abas.fechar("Início.md"), "Apoio/nota.md");
  assert.equal(abas.fechar("Apoio/nota.md"), null);
});

test("fechar aba inativa mantém a ativa e limpar encerra a pasta", () => {
  const abas = new Abas<number>();
  abas.abrir("a", 1); abas.abrir("b", 2); abas.abrir("c", 3);
  assert.equal(abas.fechar("a"), "c");
  assert.equal(abas.fechar("c"), "b");
  abas.limpar();
  assert.equal(abas.atual, null);
  assert.equal(abas.estados.size, 0);
});

test("árvore mostra pastas vazias e só os descendentes de pastas expandidas", () => {
  const docs = ["raiz.md", "Pesquisa/nota.md", "Pesquisa/Fontes/nota.md"];
  const pastas = ["Vazia", "Pesquisa", "Pesquisa/Fontes"];
  assert.deepEqual(arvoreVisivel(docs, pastas, new Set()).map(no => no.caminho), ["Pesquisa", "Vazia", "raiz.md"]);
  assert.deepEqual(arvoreVisivel(docs, pastas, new Set(["Pesquisa"])), [
    { caminho: "Pesquisa", pasta: true, profundidade: 0 },
    { caminho: "Pesquisa/Fontes", pasta: true, profundidade: 1 },
    { caminho: "Pesquisa/nota.md", pasta: false, profundidade: 1 },
    { caminho: "Vazia", pasta: true, profundidade: 0 },
    { caminho: "raiz.md", pasta: false, profundidade: 0 },
  ]);
});
