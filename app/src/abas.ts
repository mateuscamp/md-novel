// Abas pertencem à pasta aberta nesta janela (ADR 0004).
export function rotuloDaAba(nome: string, nomes: string[]): string {
  const base = (caminho: string) => caminho.split("/").at(-1)!.replace(/\.md$/i, "");
  const titulo = base(nome);
  const repetido = nomes.some(outro => outro !== nome && base(outro) === titulo);
  return repetido ? `${titulo} · ${nome.includes("/") ? nome.slice(0, nome.lastIndexOf("/")) : "raiz"}` : titulo;
}
export class Abas<T> {
  readonly estados = new Map<string, T>();
  atual: string | null = null;
  abrir(nome: string, estado: T): void { this.estados.set(nome, estado); this.atual = nome; }
  fechar(nome: string): string | null {
    const nomes = [...this.estados.keys()];
    const indice = nomes.indexOf(nome);
    this.estados.delete(nome);
    if (this.atual === nome) this.atual = nomes[indice + 1] ?? nomes[indice - 1] ?? null;
    return this.atual;
  }
  limpar(): void { this.estados.clear(); this.atual = null; }
  renomear(antes: string, depois: string): void {
    const entradas = [...this.estados.entries()];
    this.estados.clear();
    for (const [nome, estado] of entradas) this.estados.set(nome === antes ? depois : nome, estado);
    if (this.atual === antes) this.atual = depois;
  }
}

export interface NoDaArvore { caminho: string; pasta: boolean; profundidade: number }
export function arvoreVisivel(documentos: string[], pastas: string[], abertas: ReadonlySet<string>): NoDaArvore[] {
  const filhos = new Map<string, NoDaArvore[]>();
  for (const [nomes, pasta] of [[pastas, true], [documentos, false]] as const) {
    for (const caminho of nomes) {
      const partes = caminho.split("/"); partes.pop();
      const pai = partes.join("/");
      const lista = filhos.get(pai) ?? [];
      lista.push({ caminho, pasta, profundidade: partes.length });
      filhos.set(pai, lista);
    }
  }
  for (const lista of filhos.values()) lista.sort((a, b) => Number(b.pasta) - Number(a.pasta) || a.caminho.localeCompare(b.caminho, "pt"));
  const resultado: NoDaArvore[] = [];
  const pendentes = [...(filhos.get("") ?? [])].reverse();
  while (pendentes.length) {
    const no = pendentes.pop()!;
    resultado.push(no);
    if (no.pasta && abertas.has(no.caminho)) pendentes.push(...[...(filhos.get(no.caminho) ?? [])].reverse());
  }
  return resultado;
}
