// Uma transição de documento/pasta por vez; o texto fica imóvel enquanto salva.
export class Navegacao {
  private ocupada = false;
  private readonly aoOcupar: (ocupada: boolean) => void;
  constructor(aoOcupar: (ocupada: boolean) => void) { this.aoOcupar = aoOcupar; }
  async executar(tarefa: () => Promise<void>): Promise<void> {
    if (this.ocupada) return;
    this.ocupada = true;
    this.aoOcupar(true);
    try { await tarefa(); }
    finally { this.ocupada = false; this.aoOcupar(false); }
  }
}
