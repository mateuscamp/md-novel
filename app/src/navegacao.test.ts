import assert from "node:assert/strict";
import { test } from "node:test";
import { Navegacao } from "./navegacao.ts";

test("transição congela a edição até salvar e não intercala outro documento", async () => {
  const eventos: boolean[] = [];
  const navegacao = new Navegacao(ocupada => eventos.push(ocupada));
  let liberar!: () => void;
  const espera = new Promise<void>(resolve => { liberar = resolve; });
  const primeira = navegacao.executar(() => espera);
  let executou = false;
  await navegacao.executar(async () => { executou = true; });
  assert.equal(executou, false);
  assert.deepEqual(eventos, [true]);
  liberar(); await primeira;
  assert.deepEqual(eventos, [true, false]);
  await assert.rejects(navegacao.executar(async () => { throw new Error("erro"); }));
  assert.deepEqual(eventos, [true, false, true, false]);
});
