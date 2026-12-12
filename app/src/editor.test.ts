import assert from "node:assert/strict";
import { test } from "node:test";
import { rolarParaOTopo } from "./editor.ts";

test("rolarParaOTopo zera a rolagem e avisa o ouvinte com ela já zerada", () => {
  const registrados: { tipo: string; top: number; left: number }[] = [];
  const area = {
    scrollTop: 640,
    scrollLeft: 32,
    dispatchEvent(evento: Event): boolean {
      registrados.push({ tipo: evento.type, top: this.scrollTop, left: this.scrollLeft });
      return true;
    },
  };

  rolarParaOTopo(area);

  assert.equal(area.scrollTop, 0);
  assert.equal(area.scrollLeft, 0);
  assert.deepEqual(registrados, [{ tipo: "scroll", top: 0, left: 0 }]);
});
