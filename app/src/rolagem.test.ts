import assert from "node:assert/strict";
import { test } from "node:test";
import {
  BOTAO_DO_MEIO,
  depoisDe,
  type EventoDaRolagem,
  PARADA,
  passoDaRolagem,
  QUADRO_MAXIMO_MS,
  type Rolagem,
  TOLERANCIA_DA_RODA_MS,
  rolaNaVertical,
  setaDaRolagem,
  VELOCIDADE_MAXIMA,
  velocidadeDaRolagem,
  ZONA_PARADA_PX,
} from "./rolagem.ts";

const ESQUERDO = 0;
const DIREITO = 2;

/** Passa os eventos em ordem e devolve o estado final e quais foram engolidos. */
function rodar(eventos: EventoDaRolagem[], inicio: Rolagem = PARADA): { estado: Rolagem; engolidos: boolean[] } {
  let estado = inicio;
  const engolidos: boolean[] = [];
  for (const evento of eventos) {
    const depois = depoisDe(estado, evento);
    estado = depois.estado;
    engolidos.push(depois.engolir);
  }
  return { estado, engolidos };
}

const apertar = (botao: number, y = 300, podeRolar = true): EventoDaRolagem => ({ tipo: "apertar", botao, y, podeRolar });
const soltar = (botao: number): EventoDaRolagem => ({ tipo: "soltar", botao });
const clicar = (botao: number): EventoDaRolagem => ({ tipo: "clicar", botao });
const mover = (y: number): EventoDaRolagem => ({ tipo: "mover", y });

test("perto da âncora o texto não rola: a mão pode tremer", () => {
  for (const distancia of [0, 1, -1, ZONA_PARADA_PX, -ZONA_PARADA_PX]) {
    assert.equal(velocidadeDaRolagem(distancia), 0, String(distancia));
  }
});

test("abaixo da âncora o texto desce, acima sobe, na mesma velocidade", () => {
  for (const distancia of [ZONA_PARADA_PX + 1, 40, 150, 400]) {
    assert.ok(velocidadeDaRolagem(distancia) > 0, String(distancia));
    assert.equal(velocidadeDaRolagem(-distancia), -velocidadeDaRolagem(distancia), String(distancia));
  }
});

test("quanto mais longe da âncora, mais depressa, até um teto", () => {
  const distancias = [ZONA_PARADA_PX + 1, 20, 40, 80, 150, 300];
  for (let indice = 1; indice < distancias.length; indice += 1) {
    const [perto = 0, longe = 0] = [distancias[indice - 1], distancias[indice]];
    assert.ok(velocidadeDaRolagem(longe) > velocidadeDaRolagem(perto), `${perto} → ${longe}`);
  }
  // Logo depois da zona parada dá para ler rolando: menos de 100 px por segundo.
  assert.ok(velocidadeDaRolagem(ZONA_PARADA_PX + 10) < 100);
  assert.equal(velocidadeDaRolagem(100_000), VELOCIDADE_MAXIMA);
  assert.equal(velocidadeDaRolagem(-100_000), -VELOCIDADE_MAXIMA);
});

test("distância que não é número não rola", () => {
  for (const ruim of [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
    assert.equal(velocidadeDaRolagem(ruim), 0, String(ruim));
  }
});

test("o passo de cada quadro é inteiro, e a fração fica para o próximo", () => {
  assert.deepEqual(passoDaRolagem(1000, 16, 0), { passo: 16, resto: 0 });
  assert.deepEqual(passoDaRolagem(-1000, 16, 0), { passo: -16, resto: 0 });
  // Devagar: 0,48 px por quadro só vira um pixel no terceiro quadro.
  let resto = 0;
  const passos: number[] = [];
  for (let quadro = 0; quadro < 3; quadro += 1) {
    const depois = passoDaRolagem(30, 16, resto);
    passos.push(depois.passo);
    resto = depois.resto;
  }
  assert.deepEqual(passos, [0, 0, 1]);
  assert.ok(Math.abs(resto - 0.44) < 1e-9, String(resto));
});

test("um quadro atrasado não dá um salto: conta no máximo o quadro máximo", () => {
  assert.deepEqual(passoDaRolagem(1000, 2000, 0), { passo: QUADRO_MAXIMO_MS, resto: 0 });
  assert.deepEqual(passoDaRolagem(1000, -16, 0), { passo: 0, resto: 0 });
  for (const ruim of [Number.NaN, Number.POSITIVE_INFINITY]) {
    assert.deepEqual(passoDaRolagem(ruim, 16, 0), { passo: 0, resto: 0 }, `velocidade ${ruim}`);
    assert.deepEqual(passoDaRolagem(1000, ruim, 0), { passo: 0, resto: 0 }, `quadro ${ruim}`);
    assert.deepEqual(passoDaRolagem(1000, 16, ruim), { passo: 16, resto: 0 }, `resto ${ruim}`);
  }
});

test("a seta do ponteiro diz para onde o texto vai", () => {
  assert.equal(setaDaRolagem(0), "parada");
  assert.equal(setaDaRolagem(ZONA_PARADA_PX), "parada");
  assert.equal(setaDaRolagem(-ZONA_PARADA_PX), "parada");
  assert.equal(setaDaRolagem(ZONA_PARADA_PX + 1), "abaixo");
  assert.equal(setaDaRolagem(-ZONA_PARADA_PX - 1), "acima");
  assert.equal(setaDaRolagem(Number.NaN), "parada");
});

test("só rola a área com barra de rolagem e com mais texto do que cabe", () => {
  assert.equal(rolaNaVertical("auto", 5000, 800), true);
  assert.equal(rolaNaVertical("scroll", 5000, 800), true);
  assert.equal(rolaNaVertical("overlay", 5000, 800), true);
  assert.equal(rolaNaVertical("auto", 800, 800), false);
  assert.equal(rolaNaVertical("auto", 300, 800), false);
  for (const semBarra of ["visible", "hidden", "clip", ""]) {
    assert.equal(rolaNaVertical(semBarra, 5000, 800), false, semBarra);
  }
});

test("o botão do meio nunca cola: o aperto, o soltar e o clique dele são engolidos", () => {
  // Onde não há o que rolar, nada liga, e mesmo assim nada é colado.
  const semRolagem = rodar([apertar(BOTAO_DO_MEIO, 300, false), soltar(BOTAO_DO_MEIO), clicar(BOTAO_DO_MEIO)]);
  assert.deepEqual(semRolagem.engolidos, [true, true, true]);
  assert.equal(semRolagem.estado.ativa, false);
  // Onde há, liga.
  const comRolagem = rodar([apertar(BOTAO_DO_MEIO), soltar(BOTAO_DO_MEIO), clicar(BOTAO_DO_MEIO)]);
  assert.deepEqual(comRolagem.engolidos, [true, true, true]);
  assert.equal(comRolagem.estado.ativa, true);
});

test("sem rolagem ligada, os outros botões são do texto", () => {
  for (const botao of [ESQUERDO, DIREITO]) {
    const { estado, engolidos } = rodar([apertar(botao), mover(500), soltar(botao), clicar(botao)]);
    assert.deepEqual(engolidos, [false, false, false, false], String(botao));
    assert.deepEqual(estado, PARADA);
  }
});

test("clique do meio e solta: a rolagem fica ligada até o próximo clique, que é engolido inteiro", () => {
  const ligada = rodar([apertar(BOTAO_DO_MEIO, 300), soltar(BOTAO_DO_MEIO), clicar(BOTAO_DO_MEIO), mover(450)]);
  assert.deepEqual(ligada.estado, { ativa: true, ancoraY: 300, ponteiroY: 450, segurando: false, arrastou: false });
  // O clique que desliga não põe o cursor no texto nem aperta botão.
  const parada = rodar([apertar(ESQUERDO, 450), soltar(ESQUERDO), clicar(ESQUERDO)], ligada.estado);
  assert.deepEqual(parada.engolidos, [true, true, true]);
  assert.equal(parada.estado.ativa, false);
  // O clique seguinte já é do texto.
  const seguinte = rodar([apertar(ESQUERDO), soltar(ESQUERDO), clicar(ESQUERDO)], parada.estado);
  assert.deepEqual(seguinte.engolidos, [false, false, false]);
});

test("outro clique do meio também desliga", () => {
  const { estado, engolidos } = rodar([apertar(BOTAO_DO_MEIO), soltar(BOTAO_DO_MEIO), apertar(BOTAO_DO_MEIO), soltar(BOTAO_DO_MEIO)]);
  assert.equal(estado.ativa, false);
  assert.deepEqual(engolidos, [true, true, true, true]);
});

test("segurar o botão do meio e arrastar: soltar desliga", () => {
  const { estado, engolidos } = rodar([apertar(BOTAO_DO_MEIO, 300), mover(300 + ZONA_PARADA_PX + 1), soltar(BOTAO_DO_MEIO), clicar(BOTAO_DO_MEIO)]);
  assert.equal(estado.ativa, false);
  assert.deepEqual(engolidos, [true, false, true, true]);
});

test("a mão que treme dentro da zona parada não conta como arrastar", () => {
  const { estado } = rodar([apertar(BOTAO_DO_MEIO, 300), mover(300 + ZONA_PARADA_PX), mover(300 - ZONA_PARADA_PX), soltar(BOTAO_DO_MEIO)]);
  assert.equal(estado.ativa, true);
});

test("arrastar de volta para a âncora antes de soltar ainda desliga", () => {
  const { estado } = rodar([apertar(BOTAO_DO_MEIO, 300), mover(500), mover(300), soltar(BOTAO_DO_MEIO)]);
  assert.equal(estado.ativa, false);
});

test("mover o ponteiro com a rolagem solta não a desliga", () => {
  const { estado } = rodar([apertar(BOTAO_DO_MEIO, 300), soltar(BOTAO_DO_MEIO), mover(900), mover(10)]);
  assert.deepEqual(estado, { ativa: true, ancoraY: 300, ponteiroY: 10, segurando: false, arrastou: false });
});

test("Esc desliga e é engolido; outra tecla desliga e segue para o texto", () => {
  const ligada = rodar([apertar(BOTAO_DO_MEIO), soltar(BOTAO_DO_MEIO)]).estado;
  assert.deepEqual(depoisDe(ligada, { tipo: "tecla", tecla: "Escape", compondo: false }), { estado: PARADA, engolir: true });
  assert.deepEqual(depoisDe(ligada, { tipo: "tecla", tecla: "a", compondo: false }), { estado: PARADA, engolir: false });
  // Sem rolagem, o Esc é de quem o esperava (o modo foco, a busca).
  assert.deepEqual(depoisDe(PARADA, { tipo: "tecla", tecla: "Escape", compondo: false }), { estado: PARADA, engolir: false });
});

test("no meio da composição de um acento a tecla é de quem compõe: a rolagem continua", () => {
  const ligada = rodar([apertar(BOTAO_DO_MEIO), soltar(BOTAO_DO_MEIO)]).estado;
  for (const tecla of ["Escape", "Dead", "a"]) {
    assert.deepEqual(depoisDe(ligada, { tipo: "tecla", tecla, compondo: true }), { estado: ligada, engolir: false }, tecla);
  }
});

test("sair da janela desliga", () => {
  const ligada = rodar([apertar(BOTAO_DO_MEIO), soltar(BOTAO_DO_MEIO)]).estado;
  assert.deepEqual(depoisDe(ligada, { tipo: "parar" }), { estado: PARADA, engolir: false });
});

test("a roda do mouse desliga, mas não o passo que escapa ao apertar a própria roda", () => {
  const solta = rodar([apertar(BOTAO_DO_MEIO), soltar(BOTAO_DO_MEIO)]).estado;
  assert.deepEqual(depoisDe(solta, { tipo: "roda", aposLigarMs: TOLERANCIA_DA_RODA_MS + 1 }), { estado: PARADA, engolir: false });
  // Logo depois de ligar, o passo é da mão apertando a roda.
  assert.deepEqual(depoisDe(solta, { tipo: "roda", aposLigarMs: 40 }), { estado: solta, engolir: false });
  // Com o botão do meio apertado, a roda é o próprio botão: não desliga nunca.
  const segurando = rodar([apertar(BOTAO_DO_MEIO), mover(500)]).estado;
  assert.deepEqual(depoisDe(segurando, { tipo: "roda", aposLigarMs: 5000 }), { estado: segurando, engolir: false });
  assert.deepEqual(depoisDe(PARADA, { tipo: "roda", aposLigarMs: 5000 }), { estado: PARADA, engolir: false });
});

test("Shift, Ctrl, Alt e Super sozinhos não desligam: são o começo de outra tecla", () => {
  const ligada = rodar([apertar(BOTAO_DO_MEIO), soltar(BOTAO_DO_MEIO)]).estado;
  for (const tecla of ["Shift", "Control", "Alt", "AltGraph", "Meta"]) {
    assert.deepEqual(depoisDe(ligada, { tipo: "tecla", tecla, compondo: false }), { estado: ligada, engolir: false }, tecla);
  }
});

test("o clique pendente acaba na primeira tecla: Enter num botão não é engolido", () => {
  // O aperto que desligou foi solto sem `click` do mouse (soltou em outro lugar).
  const ligada = rodar([apertar(BOTAO_DO_MEIO), soltar(BOTAO_DO_MEIO)]).estado;
  const parada = rodar([apertar(ESQUERDO), soltar(ESQUERDO)], ligada).estado;
  // Enter num botão: o `keydown` e depois um `click` com o botão esquerdo.
  const teclado = rodar([{ tipo: "tecla", tecla: "Enter", compondo: false }, clicar(ESQUERDO)], parada);
  assert.deepEqual(teclado.engolidos, [false, false]);
  assert.deepEqual(teclado.estado, PARADA);
});

test("um clique que nunca chegou não engole o clique seguinte", () => {
  // O botão que desligou foi solto fora da janela: o clique dele não veio.
  const ligada = rodar([apertar(BOTAO_DO_MEIO), soltar(BOTAO_DO_MEIO)]).estado;
  const parada = rodar([apertar(ESQUERDO), soltar(ESQUERDO)], ligada).estado;
  const seguinte = rodar([apertar(ESQUERDO), soltar(ESQUERDO), clicar(ESQUERDO)], parada);
  assert.deepEqual(seguinte.engolidos, [false, false, false]);
});
