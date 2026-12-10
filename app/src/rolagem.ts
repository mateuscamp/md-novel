// Rolagem automática pelo botão do meio do mouse, como no Windows e no
// Firefox: o clique do meio deixa uma âncora na tela, e o texto rola para o
// lado em que o ponteiro se afasta dela, mais depressa quanto mais longe. No
// Linux o clique do meio colaria a seleção primária no capítulo; aqui ele
// nunca cola (pedido do autor, 2026-12-10). As regras ficam aqui, puras; quem
// liga na janela é o `main.ts`.

/** O `button` do evento de mouse do botão do meio (a roda apertada). */
export const BOTAO_DO_MEIO = 1;
/** Em volta da âncora o ponteiro pode tremer sem rolar, e segurar o botão
 *  sem sair daqui ainda é um clique, não um arrasto. */
export const ZONA_PARADA_PX = 12;
/** Teto da velocidade, em pixels por segundo. */
export const VELOCIDADE_MAXIMA = 5000;
/** Um quadro que demorou mais que isto (a janela travou, o sistema dormiu)
 *  conta só isto: a rolagem não dá salto. */
export const QUADRO_MAXIMO_MS = 50;
/** A roda é o próprio botão do meio, e apertá-la costuma soltar um passo
 *  de rolagem sem querer: esse passo, logo depois de ligar, não desliga. */
export const TOLERANCIA_DA_RODA_MS = 300;
/** Sozinhas, são o começo de outra tecla (Ctrl para o zoom, Shift para a
 *  maiúscula), não um pedido para parar. */
const TECLAS_MODIFICADORAS = new Set(["Shift", "Control", "Alt", "AltGraph", "Meta"]);

/** Pixels por segundo para cada pixel além da zona parada, e o quanto a
 *  velocidade acelera com a distância: perto da âncora dá para ler rolando,
 *  longe dela o capítulo passa depressa. */
const PIXELS_POR_SEGUNDO_POR_PIXEL = 6;
const ACELERACAO = 1 / 50;

/** Pixels por segundo, positivo para baixo, para o ponteiro a `distancia`
 *  pixels da âncora (positiva abaixo dela). */
export function velocidadeDaRolagem(distancia: number): number {
  if (!Number.isFinite(distancia) || Math.abs(distancia) <= ZONA_PARADA_PX) return 0;
  const alem = Math.abs(distancia) - ZONA_PARADA_PX;
  const velocidade = Math.min(VELOCIDADE_MAXIMA, alem * PIXELS_POR_SEGUNDO_POR_PIXEL + alem * alem * ACELERACAO);
  return Math.sign(distancia) * velocidade;
}

/** Quanto rolar num quadro de `ms` milissegundos, em pixels inteiros, e a
 *  fração que fica para o próximo quadro: devagar, um pixel pode levar
 *  vários quadros para juntar. */
export function passoDaRolagem(velocidade: number, ms: number, resto: number): { passo: number; resto: number } {
  if (!Number.isFinite(velocidade)) return { passo: 0, resto: 0 };
  const duracao = Number.isFinite(ms) ? Math.min(Math.max(ms, 0), QUADRO_MAXIMO_MS) : 0;
  const total = (Number.isFinite(resto) ? resto : 0) + (velocidade * duracao) / 1000;
  const passo = Math.trunc(total);
  return { passo, resto: total - passo };
}

export type Seta = "parada" | "acima" | "abaixo";

/** O desenho do ponteiro enquanto a rolagem está ligada. */
export function setaDaRolagem(distancia: number): Seta {
  if (velocidadeDaRolagem(distancia) === 0) return "parada";
  return distancia < 0 ? "acima" : "abaixo";
}

/** Se a área tem barra de rolagem vertical e mais conteúdo do que cabe: é a
 *  primeira assim, de onde o botão foi apertado para fora, que rola. */
export function rolaNaVertical(overflowY: string, alturaDoConteudo: number, alturaVisivel: number): boolean {
  return (overflowY === "auto" || overflowY === "scroll" || overflowY === "overlay") && alturaDoConteudo > alturaVisivel;
}

/** Desligada, `engolirBotao` é o botão cujo soltar e cujo clique ainda são
 *  da rolagem (o aperto dele foi engolido). Ligada, `segurando` diz se o
 *  botão do meio que a ligou ainda está apertado, e `arrastou`, se o
 *  ponteiro já saiu da zona parada com ele apertado. */
export type Rolagem =
  | { ativa: false; engolirBotao: number | null }
  | { ativa: true; ancoraY: number; ponteiroY: number; segurando: boolean; arrastou: boolean };

export const PARADA: Rolagem = { ativa: false, engolirBotao: null };

/** O que a janela conta para a rolagem. `podeRolar` é se há, debaixo do
 *  ponteiro, uma área que rola (`rolaNaVertical`); `roda` traz quanto tempo
 *  faz que a rolagem ligou; `parar` é a janela perdendo o foco. */
export type EventoDaRolagem =
  | { tipo: "apertar"; botao: number; y: number; podeRolar: boolean }
  | { tipo: "mover"; y: number }
  | { tipo: "soltar"; botao: number }
  | { tipo: "clicar"; botao: number }
  | { tipo: "tecla"; tecla: string; compondo: boolean }
  | { tipo: "roda"; aposLigarMs: number }
  | { tipo: "parar" };

/** O estado depois de um evento, e se o evento é engolido: nem o texto nem
 *  o navegador o veem (no Linux, é o que impede a colagem do botão do meio). */
export function depoisDe(estado: Rolagem, evento: EventoDaRolagem): { estado: Rolagem; engolir: boolean } {
  switch (evento.tipo) {
    case "apertar":
      // Com a rolagem ligada, qualquer botão a desliga, e o clique inteiro é dela.
      if (estado.ativa) return { estado: { ativa: false, engolirBotao: evento.botao }, engolir: true };
      if (evento.botao !== BOTAO_DO_MEIO) return { estado: PARADA, engolir: false };
      if (!evento.podeRolar) return { estado: { ativa: false, engolirBotao: BOTAO_DO_MEIO }, engolir: true };
      return {
        estado: { ativa: true, ancoraY: evento.y, ponteiroY: evento.y, segurando: true, arrastou: false },
        engolir: true,
      };
    case "mover":
      if (!estado.ativa) return { estado, engolir: false };
      return {
        estado: {
          ...estado,
          ponteiroY: evento.y,
          arrastou: estado.arrastou || (estado.segurando && Math.abs(evento.y - estado.ancoraY) > ZONA_PARADA_PX),
        },
        engolir: false,
      };
    case "soltar":
      if (!estado.ativa) return { estado, engolir: estado.engolirBotao === evento.botao };
      if (evento.botao !== BOTAO_DO_MEIO || !estado.segurando) return { estado, engolir: false };
      // Segurou e arrastou: soltar desliga. Só clicou: fica ligada até o próximo clique.
      if (estado.arrastou) return { estado: { ativa: false, engolirBotao: BOTAO_DO_MEIO }, engolir: true };
      return { estado: { ...estado, segurando: false }, engolir: true };
    case "clicar":
      if (estado.ativa) return { estado, engolir: evento.botao === BOTAO_DO_MEIO };
      if (estado.engolirBotao === evento.botao) return { estado: PARADA, engolir: true };
      return { estado, engolir: false };
    case "tecla":
      // Desligada, a tecla só encerra o clique pendente: o `click` que vier
      // agora é do teclado (Enter num botão), não do aperto que desligou.
      if (!estado.ativa) return { estado: PARADA, engolir: false };
      // No meio da composição de um acento a tecla é de quem está compondo.
      if (evento.compondo || TECLAS_MODIFICADORAS.has(evento.tecla)) return { estado, engolir: false };
      return { estado: PARADA, engolir: evento.tecla === "Escape" };
    case "roda":
      if (!estado.ativa || estado.segurando || evento.aposLigarMs <= TOLERANCIA_DA_RODA_MS) return { estado, engolir: false };
      return { estado: PARADA, engolir: false };
    case "parar":
      return { estado: PARADA, engolir: false };
  }
}
