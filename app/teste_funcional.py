"""Teste funcional do app de desktop: abre o programa de verdade numa pasta
de livro temporária, deixa a interface digitar uma frase e confere o que
chegou ao disco e o que o navegador aplicou.

Uso: python3 -I teste_funcional.py [--na-tela] [--passada=N] <binário md-novel-app> [png da janela]

`--passada=N` roda só a passada N (de 1 a 18), para conferir uma mudança sem
esperar as outras; dizer que a interface funciona pede as dezoito.

Por padrão o app abre num display virtual invisível (`xvfb-run`), para não
pôr janela na tela de quem está trabalhando. `--na-tela` abre na sessão
gráfica de verdade. O png, se pedido, é tirado depois de exportar; as
passadas 4, 5, 12, 15 e 16 gravam ao lado dele `<nome>-escuro.png`,
`<nome>-foco.png`, `<nome>-corretor.png`, `<nome>-livros.png` (o menu dos
livros aberto) e `<nome>-busca.png` (os achados da busca no livro).

Dezoito passadas:
1. salvamento automático: digita e espera o app salvar sozinho; confere
   também a lateral, a contagem de palavras ao vivo, o tema claro e o realce
   do Markdown;
2. fechar a janela logo depois de digitar: o texto tem de chegar ao disco
   antes de a janela fechar.
3. exportar logo depois de digitar: o capítulo é salvo antes, e o .docx sai
   com os capítulos em ordem e o estilo do livro.
4. tema escuro: a folha fica mais escura que a tinta.
5. modo foco: somem a lateral e as barras, e os avisos continuam na tela.
6. a escolha de tema fica guardada: clica no botão, fecha, abre de novo.
7. criar o estilo.yaml: numa pasta sem ele, o botão do aviso grava o modelo,
   a tela passa a usá-lo e o que foi digitado não se perde.
8. conforto: Ctrl+= e Ctrl+rolagem aproximam o texto e a folha, sem mexer na
   lateral nem nas barras, F9 esconde a
   lateral, F10 leva a linha do cursor para o meio; ao abrir de novo, as
   três escolhas voltam.
9. escrita: aspas e hifens digitados viram aspas curvas e travessão, o botão
   desliga a troca, e Ctrl+F abre a busca em português e acha a palavra.
10. sessão: define a meta do dia, troca de capítulo (e confere que o
    novo capítulo abre no topo) e fecha; aberto de novo
    sem dizer a pasta, o app volta ao mesmo livro, capítulo e cursor, com a
    conta de palavras de hoje.
11. capítulo novo: o botão da lateral sugere o próximo número, cria o
    arquivo vazio e abre nele; o mesmo nome de novo é recusado.
12. corretor ortográfico: com o dicionário pt_BR instalado, duas palavras
    erradas digitadas ganham o sublinhado vermelho (contado na fotografia da
    tela); pedindo uma língua sem dicionário, o app avisa. Só no Linux e no
    display virtual; sem o `hunspell-pt-br` instalado esta passada reprova.
13. painel de estilo: mudar o tamanho e o alinhamento no painel muda o texto
    na hora e o estilo.yaml; o estilo nomeado herda; cria-se e apaga-se um
    estilo; um valor que o Word não guarda fica só no aviso do painel.
14. parágrafos como no Word: a linha em branco entre dois parágrafos não
    ocupa espaço, a quebra de cena (`&nbsp;`) fica em branco com a altura de
    uma linha e aparece só com o cursor nela (não com o capítulo todo
    selecionado) e não conta como palavra, Enter cria parágrafo (com a linha em branco no arquivo),
    Backspace junta, o app oferece converter `\\--` e aspas retas ao abrir o
    capítulo, e o botão da barra de baixo converte, com desfazer.
15. vários livros: duplo clique renomeia o arquivo do capítulo e F2 abre o
    mesmo campo; o menu do nome do livro lista os lembrados, renomeia a
    pasta do livro (voltando ao mesmo capítulo e cursor), troca para o
    outro livro, tira um da lista sem apagar a pasta e cria um livro novo,
    vazio, onde o seletor (aqui, a variável do teste) mandar.
16. buscar no livro: Ctrl+Shift+F, até de dentro do modo foco, troca a
    lista de capítulos pelo campo de busca; o termo sem acento e em maiúsculas acha as ocorrências de todos
    os capítulos, contadas aqui por outra conta; clicar num achado de outro
    capítulo o abre com o trecho selecionado; Esc devolve os capítulos.
17. rolagem automática: o botão do meio de verdade (`xdotool`) não cola
    (o WebKitGTK não chega a disparar o `paste`); clicado e solto, o texto
    rola para onde o ponteiro vai até o clique seguinte, que não mexe no
    cursor; segurado e arrastado, rola até soltar. Só no display virtual, e
    precisa do `xdotool`.
18. Livro/Projeto: árvore de subpastas, abas com cursor e desfazer, arquivos
    homônimos, histórico separado e janela de apoio que salva e fecha sozinha.

O app roda com a pasta de dados dele num temporário: o teste não lê nem
muda a escolha de tema de quem usa o programa nesta máquina. Por isso as
fontes instaladas só para o usuário (`~/.local/share/fonts`) também ficam de
fora: o teste só enxerga as fontes do sistema.

Não roda no CI. Sem `xvfb-run` instalado ele precisa de `--na-tela`. No
display virtual a captura usa o `import` do ImageMagick; na tela de verdade
só acontece no Hyprland e pega apenas o retângulo da janela do app.
"""

import json
import os
import pathlib
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import zipfile

LIMITE_SEGUNDOS = 60
FRASE = " Frase digitada pelo teste funcional."
# O salvamento automático espera 1,5 s. Fechar tem de salvar antes disso,
# senão quem salvou foi o temporizador e a passada 2 não provou nada.
PRAZO_PARA_FECHAR_SEGUNDOS = 1.3
RAIZ = pathlib.Path(__file__).resolve().parent.parent
ABERTURA = (
    "# Capítulo um\r\n\r\n"
    '::: {custom-style="Epígrafe"}\r\n'
    "A pele guarda o que a memória solta.\r\n"
    ":::\r\n\r\n"
    "Um parágrafo com *ênfase*, com **força** e com ~~um corte~~.\r\n\r\n"
)
PARAGRAFO = (
    "A casa ficava no alto do morro e de lá se via o rio inteiro quando a "
    "neblina deixava. Ela abria as janelas antes do café e esperava o barulho "
    "dos barcos que desciam carregados de sal e de farinha.\r\n\r\n"
)
# No fim do capítulo, longe da captura: um título colado num parágrafo, que
# para o Pandoc é texto do parágrafo e na tela não pode ficar com cara de título.
COLADO = "Um parágrafo com um título colado.\r\n# Para o Pandoc isto não é título\r\n\r\n"
SEGUNDO_CAPITULO = "# Capítulo dois\n\nOutro capítulo.\n".encode()
PALAVRAS_DA_FRASE = 5
# Um estilo com fonte que não existe: o app avisa, e o aviso tem de continuar
# na tela no modo foco.
ESTILO_COM_FONTE_AUSENTE = "\n  Placa:\n    fonte: Fonte Que Nao Existe 0000\n"
FORA_DA_TELA = os.environ.get("MD_NOVEL_TESTE_FORA_DA_TELA") == "1"
TEM_HYPRLAND = (
    shutil.which("hyprctl") is not None
    and shutil.which("grim") is not None
    and "HYPRLAND_INSTANCE_SIGNATURE" in os.environ
)


def contar_palavras(texto: str) -> int:
    """A regra de `crates/workspace/src/texto.rs`, refeita aqui para conferir
    o número que aparece na tela sem perguntar ao próprio app."""
    return sum(
        1
        for linha in texto.splitlines()
        if not linha.lstrip().startswith(":::")
        for trecho in linha.replace("&nbsp;", " ").split()
        if any(caractere.isalnum() for caractere in trecho)
    )


def contar_caracteres(texto: str) -> int:
    """A regra de `crates/workspace/src/texto.rs`, refeita aqui para conferir
    os caracteres com espaço na tela sem perguntar ao próprio app."""
    def limpar(trecho: str) -> str:
        return trecho.replace("&nbsp;", " ").replace("*", "").replace("~~", "")

    total = 0
    em_paragrafo = False
    for linha in texto.splitlines():
        if linha.lstrip().startswith(":::") or linha.strip() == "&nbsp;":
            em_paragrafo = False
            continue
        if not em_paragrafo and linha.startswith("#"):
            resto = linha.lstrip("#")
            if resto == "" or resto[0].isspace():
                titulo = resto.strip().rstrip("#").replace("*", "").strip()
                total += len(limpar(titulo))
                continue
        em_paragrafo = linha.strip() != ""
        total += len(limpar(linha))
    return total


def inteiro(texto: str) -> int:
    return int(texto.replace(".", ""))


def claridade(linha: str, nome: str) -> float | None:
    """A claridade (0 a 255) da cor `nome=rgb(r, g, b)` numa linha da interface."""
    achado = re.search(rf"{nome}=rgba?\((\d+), (\d+), (\d+)", linha)
    if achado is None:
        return None
    vermelho, verde, azul = (int(valor) for valor in achado.groups())
    return 0.2126 * vermelho + 0.7152 * verde + 0.0722 * azul


def montar_livro(pasta: pathlib.Path, estilo_a_mais: str = "") -> bytes:
    estilo = (RAIZ / "exemplos" / "estilo.yaml").read_text(encoding="utf-8")
    (pasta / "estilo.yaml").write_text(estilo + estilo_a_mais, encoding="utf-8")
    # CR LF de propósito: salvar tem de manter o formato do arquivo.
    primeiro = (ABERTURA + PARAGRAFO * 60 + COLADO).encode()
    (pasta / "01-abertura.md").write_bytes(primeiro)
    (pasta / "02-a-casa.md").write_bytes(SEGUNDO_CAPITULO)
    return primeiro


def hyprctl(*argumentos: str):
    return json.loads(subprocess.run(["hyprctl", *argumentos, "-j"], capture_output=True, text=True, check=True).stdout)


def janela_do_app(pid: int) -> dict | None:
    return next((cliente for cliente in hyprctl("clients") if cliente.get("pid") == pid), None)


def capturar(pid: int, destino: str) -> str:
    janela = janela_do_app(pid)
    visiveis = {monitor["activeWorkspace"]["id"] for monitor in hyprctl("monitors")}
    if janela is None or janela.get("workspace", {}).get("id") not in visiveis:
        return "captura: a janela não está numa área de trabalho visível; nada foi fotografado"
    (x, y), (largura, altura) = janela["at"], janela["size"]
    subprocess.run(["grim", "-g", f"{x},{y} {largura}x{altura}", destino], check=True)
    return f"captura: {largura}x{altura} em {destino}"


class App:
    """O binário rodando numa pasta de livro, com a saída lida numa thread:
    um app que não imprime nada não segura o teste além do limite."""

    def __init__(
        self,
        binario: str,
        pasta: pathlib.Path | None,
        fechar: bool = False,
        exportar_para: pathlib.Path | None = None,
        tema: str | None = "claro",
        foco: bool = False,
        cliques_no_tema: int = 0,
        dados: pathlib.Path | None = None,
        criar_estilo: bool = False,
        conforto: bool = False,
        escrita: bool = False,
        sessao: bool = False,
        capitulo_novo: bool = False,
        corretor: bool = False,
        lingua_do_corretor: str | None = None,
        painel_de_estilo: bool = False,
        paragrafos: bool = False,
        livros: bool = False,
        onde_criar_livro: pathlib.Path | None = None,
        busca: bool = False,
        rolagem: bool = False,
        projetos: bool = False,
    ):
        # A pasta de dados do app (onde o WebKit guarda a escolha de tema e o
        # cache) vai para um temporário: a de quem usa o programa não é tocada.
        # `dados` reaproveita a de outra janela, como numa segunda abertura.
        self._dados = None if dados is not None else tempfile.TemporaryDirectory(prefix="md-novel-dados-")
        dados = dados if dados is not None else pathlib.Path(self._dados.name)
        ambiente = {
            **os.environ,
            "MD_NOVEL_TESTE_DIGITAR": FRASE,
            "MD_NOVEL_TESTE_CLIQUES_NO_TEMA": str(cliques_no_tema),
            "XDG_DATA_HOME": str(dados / "dados"),
            "XDG_CACHE_HOME": str(dados / "cache"),
        }
        # Sem tema no roteiro vale a escolha guardada, como para o autor.
        ambiente.pop("MD_NOVEL_TESTE_TEMA", None)
        if tema is not None:
            ambiente["MD_NOVEL_TESTE_TEMA"] = tema
        if fechar:
            ambiente["MD_NOVEL_TESTE_FECHAR"] = "1"
        if exportar_para is not None:
            ambiente["MD_NOVEL_TESTE_EXPORTAR"] = str(exportar_para)
        if foco:
            ambiente["MD_NOVEL_TESTE_FOCO"] = "1"
        if criar_estilo:
            ambiente["MD_NOVEL_TESTE_CRIAR_ESTILO"] = "1"
        if conforto:
            ambiente["MD_NOVEL_TESTE_CONFORTO"] = "1"
        if escrita:
            ambiente["MD_NOVEL_TESTE_ESCRITA"] = "1"
        if sessao:
            ambiente["MD_NOVEL_TESTE_SESSAO"] = "1"
        if capitulo_novo:
            ambiente["MD_NOVEL_TESTE_CAPITULO_NOVO"] = "1"
        if corretor:
            ambiente["MD_NOVEL_TESTE_CORRETOR"] = "1"
        if painel_de_estilo:
            ambiente["MD_NOVEL_TESTE_PAINEL_DE_ESTILO"] = "1"
        if paragrafos:
            ambiente["MD_NOVEL_TESTE_PARAGRAFOS"] = "1"
        if livros:
            ambiente["MD_NOVEL_TESTE_LIVROS"] = "1"
        if busca:
            ambiente["MD_NOVEL_TESTE_BUSCA"] = "1"
        if rolagem:
            ambiente["MD_NOVEL_TESTE_ROLAGEM"] = "1"
        if projetos:
            ambiente["MD_NOVEL_TESTE_PROJETOS"] = "1"
        ambiente.pop("MD_NOVEL_TESTE_ONDE_CRIAR_LIVRO", None)
        if onde_criar_livro is not None:
            ambiente["MD_NOVEL_TESTE_ONDE_CRIAR_LIVRO"] = str(onde_criar_livro)
        ambiente.pop("MD_NOVEL_TESTE_LINGUA_DO_CORRETOR", None)
        if lingua_do_corretor is not None:
            ambiente["MD_NOVEL_TESTE_LINGUA_DO_CORRETOR"] = lingua_do_corretor
        self.processo = subprocess.Popen(
            # Sem pasta: o app abre o último livro, como pelo menu.
            [binario] if pasta is None else [binario, str(pasta)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=ambiente
        )
        self.linhas: list[str] = []
        self._fila: queue.Queue = queue.Queue()
        threading.Thread(target=self._ler, daemon=True).start()

    def _ler(self) -> None:
        assert self.processo.stdout is not None
        for linha in self.processo.stdout:
            self._fila.put(linha)
        self._fila.put(None)

    def esperar_linha(self, trecho: str) -> str | None:
        """Lê até uma linha da interface com o trecho. `None` no limite ou se o app fechar."""
        prazo = time.monotonic() + LIMITE_SEGUNDOS
        while True:
            try:
                linha = self._fila.get(timeout=max(0.0, prazo - time.monotonic()))
            except queue.Empty:
                return None
            if linha is None:
                return None
            self.linhas.append(linha.rstrip())
            print("  " + linha.rstrip())
            if linha.startswith("[interface]") and trecho in linha:
                return linha

    def linha_com(self, prefixo: str) -> str:
        return next((linha for linha in self.linhas if linha.startswith(f"[interface] {prefixo}")), "")

    def encerrar(self) -> None:
        self.processo.terminate()
        try:
            self.processo.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.processo.kill()
            self.processo.wait()
        if self._dados is not None:
            self._dados.cleanup()


def conferir_disco(pasta: pathlib.Path, original: bytes, falhas: list[str], passada: str) -> None:
    gravado = (pasta / "01-abertura.md").read_bytes()
    if gravado != original + FRASE.encode():
        falhas.append(f"{passada}: o capítulo no disco não é o original mais a frase digitada")
    if b"\n" in gravado.replace(b"\r\n", b""):
        falhas.append(f"{passada}: o CR LF do arquivo não foi mantido")
    if (pasta / "02-a-casa.md").read_bytes() != SEGUNDO_CAPITULO:
        falhas.append(f"{passada}: o capítulo 2 mudou")
    sobras = sorted(entrada.name for entrada in pasta.iterdir())
    if sobras != ["01-abertura.md", "02-a-casa.md", "estilo.yaml"]:
        falhas.append(f"{passada}: arquivos na pasta do livro: {sobras}")


def conferir_cursor(app: "App", falhas: list[str], passada: str) -> None:
    """O cursor tem a altura da letra (com folga para acento e perna), não a
    da linha inteira, que com entrelinha de 1,5 é bem maior."""
    medida = re.search(r"cursor: altura=(\d+)px letra=([\d.]+)px linha=([\d.]+)px", app.linha_com("cursor:"))
    if medida is None or not 0 < int(medida[1]) <= float(medida[2]) * 1.4 or not int(medida[1]) < float(medida[3]):
        falhas.append(f"{passada}: o cursor tem a altura da linha, não a da letra: {app.linha_com('cursor:')!r}")


def passada_do_salvamento_automatico(binario: str, falhas: list[str]) -> None:
    print("passada 1: salvamento automático")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria:
        pasta = pathlib.Path(temporaria)
        original = montar_livro(pasta)
        app = App(binario, pasta)
        try:
            # O roteiro termina (linha "foco:") antes de o salvamento
            # automático disparar, 1,5 s depois de digitar.
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 1: a interface não chegou ao fim do roteiro")
            elif app.esperar_linha("salvo:") is None:
                falhas.append("passada 1: o app não chegou a salvar")
        finally:
            app.encerrar()

        def exigir(condicao: bool, falha: str) -> None:
            if not condicao:
                falhas.append(f"passada 1: {falha}")

        exigir("2 capítulos, css=true" in app.linha_com("livro:"), f"livro: {app.linha_com('livro:')!r}")
        exigir("01-abertura.md" in app.linha_com("capítulo:"), f"capítulo: {app.linha_com('capítulo:')!r}")
        corpo, nomeado = app.linha_com("linha do corpo:"), app.linha_com("linha de estilo nomeado:")
        exigir("align=justify" in corpo and "indent=47.2" in corpo, f"corpo: {corpo!r}")
        exigir(
            "align=right" in nomeado and "style=italic" in nomeado and "indent=0px" in nomeado,
            f"nomeado: {nomeado!r}",
        )
        rolagem = app.linha_com("rolagem:").removeprefix("[interface] rolagem: área ").replace("px", "").split(" de ")
        exigir(len(rolagem) == 2 and int(rolagem[0]) < int(rolagem[1]), f"o editor não rola por dentro: {rolagem}")

        # A lateral e a barra de status: título, arquivo, palavras e caracteres
        # com espaço do capítulo aberto e do livro, antes e depois de digitar.
        do_capitulo = contar_palavras(original.decode())
        do_livro = do_capitulo + contar_palavras(SEGUNDO_CAPITULO.decode())
        chars_do_capitulo = contar_caracteres(original.decode())
        chars_do_livro = chars_do_capitulo + contar_caracteres(SEGUNDO_CAPITULO.decode())
        chars_da_frase = contar_caracteres(FRASE)
        for quando, palavras_a_mais, chars_a_mais in (("antes", 0, 0), ("depois", PALAVRAS_DA_FRASE, chars_da_frase)):
            linha = app.linha_com(f"contagem {quando}:")
            achado = re.search(
                r'capítulo="Capítulo: ([\d.]+) palavras · ([\d.]+) caracteres?" '
                r'livro="Livro: ([\d.]+) palavras · ([\d.]+) caracteres?" '
                r'resumo="2 capítulos · ([\d.]+) palavras" item="Capítulo um \| ([\d.]+) \| 01-abertura.md"',
                linha,
            )
            exigir(achado is not None, f"contagem {quando}: {linha!r}")
            if achado is not None:
                visto = [inteiro(numero) for numero in achado.groups()]
                esperado = [
                    do_capitulo + palavras_a_mais,
                    chars_do_capitulo + chars_a_mais,
                    do_livro + palavras_a_mais,
                    chars_do_livro + chars_a_mais,
                    do_livro + palavras_a_mais,
                    do_capitulo + palavras_a_mais,
                ]
                exigir(visto == esperado, f"contagem {quando}: na tela {visto}, esperado {esperado}")

        tema = app.linha_com("tema:")
        papel, tinta = claridade(tema, "papel"), claridade(tema, "tinta")
        exigir("tema: claro" in tema and 'botão="Tema: claro"' in tema, f"tema: {tema!r}")
        exigir(papel is not None and tinta is not None and papel > tinta, f"no tema claro o papel é mais claro que a tinta: {tema!r}")

        realce = app.linha_com("realce:")
        tamanhos = re.search(r"título=([\d.]+)px corpo=([\d.]+)px", realce)
        exigir("ênfase=italic" in realce and "forte=700" in realce, f"realce: {realce!r}")
        exigir(
            tamanhos is not None and float(tamanhos.group(1)) > float(tamanhos.group(2)),
            f"o título não ficou maior que o corpo: {realce!r}",
        )
        # O analisador do editor segue o CommonMark e vê um título no `#`
        # colado ao parágrafo; a tela tem de mostrá-lo como o Pandoc: texto.
        colado = re.search(r"texto=([\d.]+)px corpo=([\d.]+)px", app.linha_com("título colado:"))
        exigir(
            colado is not None and colado.group(1) == colado.group(2),
            f"o título colado no parágrafo ficou com tamanho de título: {app.linha_com('título colado:')!r}",
        )
        sinal = claridade(realce, "sinal")
        exigir(
            sinal is not None and tinta is not None and sinal > tinta,
            f"o sinal do Markdown não ficou mais apagado que a tinta: {realce!r} / {tema!r}",
        )

        foco = app.linha_com("foco:")
        exigir(
            "foco: desligado" in foco
            and all(f"{parte}=flex" in foco for parte in ("lateral", "barra", "status"))
            and "sair-do-foco=none" in foco,
            f"foco: {foco!r}",
        )
        conferir_cursor(app, falhas, "passada 1")
        conferir_disco(pasta, original, falhas, "passada 1")


def passada_de_fechar_a_janela(binario: str, falhas: list[str]) -> None:
    print("passada 2: fechar a janela logo depois de digitar")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria:
        pasta = pathlib.Path(temporaria)
        original = montar_livro(pasta)
        # O app pede o próprio fechamento logo depois de digitar, pelo mesmo
        # evento que o gerenciador de janelas dispara.
        app = App(binario, pasta, fechar=True)
        try:
            if app.esperar_linha("digitado pelo roteiro de teste") is None:
                falhas.append("passada 2: a interface não digitou")
                return
            digitado = time.monotonic()
            try:
                app.processo.wait(timeout=10)
            except subprocess.TimeoutExpired:
                falhas.append("passada 2: a janela não fechou depois de salvar")
                return
            demora = time.monotonic() - digitado
            print(f"  fechou {demora:.2f}s depois de digitar")
            if demora >= PRAZO_PARA_FECHAR_SEGUNDOS:
                falhas.append(f"passada 2: fechou em {demora:.2f}s; o salvamento automático pode ter salvo antes")
        finally:
            app.encerrar()
        conferir_disco(pasta, original, falhas, "passada 2")


def capturar_o_display_virtual(destino: str) -> str:
    """No display virtual a janela do app é a única coisa que existe."""
    if shutil.which("import") is None:
        return "captura: sem o `import` do ImageMagick, nada foi fotografado"
    subprocess.run(["import", "-window", "root", destino], check=True)
    return f"captura: display virtual em {destino}"


def passada_de_exportar(binario: str, captura: str | None, falhas: list[str]) -> None:
    print("passada 3: exportar para .docx logo depois de digitar")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria, tempfile.TemporaryDirectory(
        prefix="md-novel-saida-"
    ) as saida:
        pasta = pathlib.Path(temporaria)
        original = montar_livro(pasta)
        destino = pathlib.Path(saida) / "livro.docx"
        # O destino vem por variável de ambiente no lugar do seletor do sistema.
        app = App(binario, pasta, exportar_para=destino)
        try:
            if app.esperar_linha("exportado:") is None:
                falhas.append("passada 3: o app não chegou a exportar")
                return
            # Depois de exportar a janela mostra o aviso de livro exportado.
            capturar_se_pedido(app, captura, "")
        finally:
            app.encerrar()
        conferir_disco(pasta, original, falhas, "passada 3")
        if not destino.exists():
            falhas.append("passada 3: o .docx não apareceu no destino")
            return
        with zipfile.ZipFile(destino) as docx:
            documento = docx.read("word/document.xml").decode()
            estilos = docx.read("word/styles.xml").decode()
        # A frase foi digitada um instante antes: se está no .docx, o app
        # salvou o capítulo antes de exportar.
        if FRASE.strip() not in documento:
            falhas.append("passada 3: o .docx não tem a frase digitada; o capítulo não foi salvo antes de exportar")
        if '<w:pStyle w:val="Epígrafe"' not in documento:
            falhas.append("passada 3: a epígrafe não saiu com o estilo nomeado")
        if "Capítulo dois" not in documento or documento.find("Capítulo um") > documento.find("Capítulo dois"):
            falhas.append("passada 3: os capítulos não saíram em ordem")
        if '<w:jc w:val="both"' not in estilos:
            falhas.append("passada 3: o corpo não saiu justificado como manda o estilo.yaml")
        if "0 avisos" not in app.linha_com("exportado:"):
            falhas.append(f"passada 3: {app.linha_com('exportado:')!r}")


def capturar_se_pedido(app: "App", captura: str | None, sufixo: str) -> None:
    if not captura:
        return
    destino = pathlib.Path(captura)
    destino = destino.with_name(f"{destino.stem}{sufixo}{destino.suffix}")
    time.sleep(1)
    if FORA_DA_TELA:
        print("  " + capturar_o_display_virtual(str(destino)))
    elif TEM_HYPRLAND:
        print("  " + capturar(app.processo.pid, str(destino)))


def passada_do_tema_escuro(binario: str, captura: str | None, falhas: list[str]) -> None:
    print("passada 4: tema escuro")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria:
        pasta = pathlib.Path(temporaria)
        montar_livro(pasta)
        app = App(binario, pasta, tema="escuro")
        try:
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 4: a interface não chegou ao fim do roteiro")
                return
            capturar_se_pedido(app, captura, "-escuro")
        finally:
            app.encerrar()
        tema = app.linha_com("tema:")
        mesa, papel, tinta = (claridade(tema, nome) for nome in ("mesa", "papel", "tinta"))
        if "tema: escuro" not in tema or 'botão="Tema: escuro"' not in tema:
            falhas.append(f"passada 4: {tema!r}")
        if mesa is None or papel is None or tinta is None or not (mesa < papel < tinta):
            falhas.append(f"passada 4: no tema escuro a mesa é mais escura que o papel, e o papel que a tinta: {tema!r}")


def passada_do_modo_foco(binario: str, captura: str | None, falhas: list[str]) -> None:
    print("passada 5: modo foco")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria:
        pasta = pathlib.Path(temporaria)
        montar_livro(pasta, ESTILO_COM_FONTE_AUSENTE)
        app = App(binario, pasta, foco=True)
        try:
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 5: a interface não chegou ao fim do roteiro")
                return
            capturar_se_pedido(app, captura, "-foco")
        finally:
            app.encerrar()
        foco = app.linha_com("foco:")
        if "foco: ligado" not in foco or any(f"{parte}=none" not in foco for parte in ("lateral", "barra", "status")):
            falhas.append(f"passada 5: a lateral e as barras não sumiram: {foco!r}")
        # O aviso da fonte que falta continua na tela, e há como sair do foco.
        if "avisos=none" in foco or "sair-do-foco=none" in foco:
            falhas.append(f"passada 5: o aviso ou o botão de sair do foco não estão na tela: {foco!r}")


def passada_da_escolha_de_tema(binario: str, falhas: list[str]) -> None:
    print("passada 6: a escolha de tema fica guardada")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria, tempfile.TemporaryDirectory(
        prefix="md-novel-dados-"
    ) as dados:
        pasta = pathlib.Path(temporaria)
        montar_livro(pasta)
        # Primeira janela: dois cliques no botão (sistema, claro, escuro) e
        # fecha em seguida, como o autor fecharia.
        app = App(binario, pasta, tema=None, cliques_no_tema=2, fechar=True, dados=pathlib.Path(dados))
        try:
            if app.esperar_linha("digitado pelo roteiro de teste") is None:
                falhas.append("passada 6: a primeira janela não chegou ao fim do roteiro")
                return
            try:
                app.processo.wait(timeout=10)
            except subprocess.TimeoutExpired:
                falhas.append("passada 6: a primeira janela não fechou")
                return
        finally:
            app.encerrar()
        if 'tema: escuro; botão="Tema: escuro"' not in app.linha_com("tema:"):
            falhas.append(f"passada 6: os dois cliques não levaram ao tema escuro: {app.linha_com('tema:')!r}")
        # Segunda janela, na mesma pasta de dados e sem tema no roteiro.
        app = App(binario, pasta, tema=None, dados=pathlib.Path(dados))
        try:
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 6: a segunda janela não chegou ao fim do roteiro")
                return
        finally:
            app.encerrar()
        if 'tema: escuro; botão="Tema: escuro"' not in app.linha_com("tema:"):
            falhas.append(f"passada 6: a escolha não ficou guardada: {app.linha_com('tema:')!r}")


def passada_de_criar_o_estilo(binario: str, falhas: list[str]) -> None:
    print("passada 7: criar o estilo.yaml pelo botão do aviso")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria:
        pasta = pathlib.Path(temporaria)
        original = montar_livro(pasta)
        modelo = (pasta / "estilo.yaml").read_bytes()
        (pasta / "estilo.yaml").unlink()
        app = App(binario, pasta, criar_estilo=True)
        try:
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 7: a interface não chegou ao fim do roteiro")
                return
            if app.esperar_linha("salvo:") is None:
                falhas.append("passada 7: o app não chegou a salvar")
                return
        finally:
            app.encerrar()
        antes = app.linha_com("linha do corpo:")
        botao = app.linha_com("botão do estilo:")
        depois = app.linha_com("depois de criar o estilo:")
        if "css=false" not in app.linha_com("livro:") or "align=justify" in antes:
            falhas.append(f"passada 7: a pasta sem estilo já abriu com estilo: {antes!r}")
        if 'botão do estilo: "Criar estilo.yaml"' not in botao:
            falhas.append(f"passada 7: o aviso não tem o botão de criar o estilo: {botao!r}")
        # O corpo do modelo é justificado; sai o aviso com o botão e entra o de "feito".
        if "align=justify" not in depois or "feito" not in depois:
            falhas.append(f"passada 7: a tela não passou a usar o estilo criado: {depois!r}")
        gravado = pasta / "estilo.yaml"
        if not gravado.is_file() or gravado.read_bytes() != modelo:
            falhas.append("passada 7: o estilo.yaml gravado não é o exemplos/estilo.yaml")
        # O capítulo com a frase digitada, o outro intacto e mais nada na pasta.
        conferir_disco(pasta, original, falhas, "passada 7")


# O que o roteiro do conforto mede: o tamanho do texto, a largura da folha, o
# tamanho da letra da lateral e a largura da janela.
MEDIDAS_DO_ZOOM = re.compile(r"texto=([\d.]+)px folha=(\d+)px moldura=([\d.]+px) janela=(\d+)px")


def passada_do_conforto(binario: str, falhas: list[str]) -> None:
    print("passada 8: zoom, lateral e máquina de escrever, e as escolhas guardadas")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria, tempfile.TemporaryDirectory(
        prefix="md-novel-dados-"
    ) as dados:
        pasta = pathlib.Path(temporaria)
        montar_livro(pasta)
        # Primeira janela: usa as teclas e fecha, como o autor fecharia.
        app = App(binario, pasta, conforto=True, fechar=True, dados=pathlib.Path(dados))
        try:
            if app.esperar_linha("tela cheia:") is None:
                falhas.append("passada 8: a primeira janela não chegou ao fim do roteiro")
                return
            try:
                app.processo.wait(timeout=10)
            except subprocess.TimeoutExpired:
                falhas.append("passada 8: a primeira janela não fechou")
                return
        finally:
            app.encerrar()
        abertura = app.linha_com("conforto ao abrir:")
        if "zoom=100%" not in abertura or "lateral=flex" not in abertura or "máquina=desligada" not in abertura:
            falhas.append(f"passada 8: a janela nova não abriu no padrão: {abertura!r}")
        # Dois Ctrl+= e uma rolagem para baixo: 100, 110, 120, 110.
        zoom = app.linha_com("zoom:")
        medidas = MEDIDAS_DO_ZOOM.findall(zoom)
        if 'botão="110%"' not in zoom or len(medidas) != 2:
            falhas.append(f"passada 8: o zoom não chegou a 110%: {zoom!r}")
        else:
            (texto, folha, moldura, janela), (texto_perto, folha_perto, moldura_perto, janela_perto) = medidas
            # Só o texto e a folha crescem; a moldura e a janela ficam como estavam.
            if abs(float(texto_perto) - float(texto) * 1.1) > 0.05 or not int(folha_perto) > int(folha):
                falhas.append(f"passada 8: o texto e a folha não aproximaram 10%: {zoom!r}")
            if moldura_perto != moldura or janela_perto != janela:
                falhas.append(f"passada 8: o zoom mexeu na moldura ou na janela, e é só do texto: {zoom!r}")
        if "lateral: none apertado=true" not in app.linha_com("lateral:"):
            falhas.append(f"passada 8: F9 não escondeu a lateral: {app.linha_com('lateral:')!r}")
        maquina = app.linha_com("máquina:")
        desvios = re.search(r"antes=(\d+)px de (\d+)px depois=(\d+)px", maquina)
        # Antes o cursor está no fim da tela; depois, a menos de duas linhas do meio.
        if "máquina: ligada" not in maquina or desvios is None or not (
            int(desvios[3]) < 60 and int(desvios[1]) > int(desvios[2]) / 4
        ):
            falhas.append(f"passada 8: F10 não levou a linha do cursor para o meio: {maquina!r}")
        if "pedido aceito (true e depois false)" not in app.linha_com("tela cheia:"):
            falhas.append(f"passada 8: {app.linha_com('tela cheia:')!r}")
        # Segunda janela, na mesma pasta de dados e sem tocar em nada.
        app = App(binario, pasta, dados=pathlib.Path(dados))
        try:
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 8: a segunda janela não chegou ao fim do roteiro")
                return
        finally:
            app.encerrar()
        abertura = app.linha_com("conforto ao abrir:")
        if "zoom=110%" not in abertura or "lateral=none" not in abertura or "máquina=ligada" not in abertura:
            falhas.append(f"passada 8: as escolhas não ficaram guardadas: {abertura!r}")
        reaberta = MEDIDAS_DO_ZOOM.findall(abertura)
        if len(medidas) == 2 and (len(reaberta) != 1 or reaberta[0][0] != medidas[1][0]):
            falhas.append(f"passada 8: o zoom guardado não foi aplicado ao abrir: {abertura!r}")


def pontos_da_selecao(imagem: pathlib.Path) -> int:
    """Quantos pontos da fotografia têm a cor da seleção no tema claro
    (`--selecao: #e6d3b3`, RGB 230, 211, 179). O papel é (255, 253, 248) e a
    mesa (236, 231, 221): só a faixa de seleção cai nessa faixa quente."""
    saida = subprocess.run(
        [
            "magick",
            str(imagem),
            "-color-threshold",
            "sRGB(224,205,173)-sRGB(236,217,185)",
            "-format",
            "%[fx:int(mean*w*h+0.5)]",
            "info:",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return int(saida)


def passada_da_escrita(binario: str, falhas: list[str]) -> None:
    print("passada 9: aspas, travessão, seleção por arraste e busca")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria, tempfile.TemporaryDirectory(
        prefix="md-novel-captura-"
    ) as capturas:
        pasta = pathlib.Path(temporaria)
        montar_livro(pasta)
        antes, depois = pathlib.Path(capturas) / "antes.png", pathlib.Path(capturas) / "depois.png"
        fotografou = False
        app = App(binario, pasta, escrita=True)
        try:
            if app.esperar_linha("seleção: antes de arrastar") is None:
                falhas.append("passada 9: a interface não chegou ao trecho da seleção")
                return
            if FORA_DA_TELA and shutil.which("import") is not None and shutil.which("magick") is not None:
                capturar_o_display_virtual(str(antes))
            if app.esperar_linha("seleção por arraste:") is None:
                falhas.append("passada 9: a interface não concluiu o arraste de seleção")
                return
            if FORA_DA_TELA and shutil.which("import") is not None and shutil.which("magick") is not None:
                capturar_o_display_virtual(str(depois))
                fotografou = True
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 9: a interface não chegou ao fim do roteiro")
                return
        finally:
            app.encerrar()
        ligada = app.linha_com("tipografia: ligada")
        desligada = app.linha_com("tipografia: desligada")
        if "fim=[ “oi” — d’]" not in ligada:
            falhas.append(f"passada 9: as aspas e o travessão não entraram ao digitar: {ligada!r}")
        if 'fim=[ "x" --] apertado=false' not in desligada:
            falhas.append(f"passada 9: com o botão desligado o sinal não ficou reto: {desligada!r}")
        if 'fim=["c" --]' not in app.linha_com("tipografia: em código"):
            falhas.append(f"passada 9: dentro de um bloco de código o sinal foi trocado: {app.linha_com('tipografia: em código')!r}")
        arraste = app.linha_com("seleção por arraste:")
        achado_arraste = re.search(
            r'texto="([^"]+)" barra="Seleção: ([\d.]+) palavras? · ([\d.]+) caracteres?" camada=(-?\d+)/(\S+) linha=(\S+)/(-?\d+|auto) cursor=(-?\d+) retângulo=(\d+)x(\d+) cliqueNoTexto=(true|false)',
            arraste,
        )
        if achado_arraste is None:
            falhas.append(f"passada 9: a seleção por arraste não funcionou: {arraste!r}")
        else:
            texto_sel, pal_sel, chars_sel, z_sel, pe_sel, pos_linha, z_linha, z_cur, larg, alt, clique_ok = achado_arraste.groups()
            z_sel_i, z_cur_i = int(z_sel), int(z_cur)
            z_linha_i = int(z_linha) if z_linha != "auto" else 0
            if "\\n" in texto_sel or not texto_sel.startswith("Um parágrafo"):
                falhas.append(f"passada 9: o arraste de clique simples não selecionou o trecho esperado: {arraste!r}")
            if inteiro(pal_sel) != contar_palavras(texto_sel) or inteiro(chars_sel) != contar_caracteres(texto_sel):
                falhas.append(f"passada 9: contagem da seleção não bate com o trecho selecionado: {arraste!r}")
            if not (z_sel_i > 0 and pe_sel == "none" and pos_linha == "relative" and z_sel_i < z_linha_i < z_cur_i):
                falhas.append(f"passada 9: a camada de seleção ficou atrás do papel ou na frente do texto: {arraste!r}")
            if not (int(larg) > 20 and int(alt) > 10 and clique_ok == "true"):
                falhas.append(f"passada 9: retângulo de seleção ou clique no texto falhou: {arraste!r}")
        if fotografou:
            pontos_antes, pontos_depois = pontos_da_selecao(antes), pontos_da_selecao(depois)
            print(f"  pontos da seleção na tela: {pontos_antes} antes, {pontos_depois} depois")
            if pontos_depois - pontos_antes < 500:
                falhas.append(
                    f"passada 9: o realce da seleção não apareceu na tela ({pontos_antes} pontos antes, {pontos_depois} depois)"
                )
        painel = app.linha_com("busca: painel")
        if "painel=true" not in painel or 'campo="Buscar"' not in painel or "substituir todos" not in painel:
            falhas.append(f"passada 9: Ctrl+F não abriu a busca em português: {painel!r}")
        if 'busca: achou="neblina"' not in app.linha_com("busca: achou"):
            falhas.append(f"passada 9: a busca não selecionou a palavra: {app.linha_com('busca: achou')!r}")


def passada_da_sessao(binario: str, falhas: list[str]) -> None:
    print("passada 10: reabrir onde parou e a meta do dia")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria, tempfile.TemporaryDirectory(
        prefix="md-novel-dados-"
    ) as dados:
        pasta = pathlib.Path(temporaria)
        montar_livro(pasta)
        # Deixa o segundo capítulo longo (em LF como o original) para ter rolagem.
        (pasta / "02-a-casa.md").write_bytes(
            SEGUNDO_CAPITULO + b"\n" + (PARAGRAFO.replace("\r\n", "\n") * 60).encode()
        )
        # Primeira janela: meta de 50, segundo capítulo, cursor na posição 7, fecha.
        app = App(binario, pasta, sessao=True, fechar=True, dados=pathlib.Path(dados))
        try:
            if app.esperar_linha("onde guardado:") is None:
                falhas.append("passada 10: a primeira janela não chegou ao fim do roteiro")
                return
            try:
                app.processo.wait(timeout=10)
            except subprocess.TimeoutExpired:
                falhas.append("passada 10: a primeira janela não fechou")
                return
        finally:
            app.encerrar()
        abertura = app.linha_com("onde:")
        if 'capítulo=01-abertura.md posição=0 hoje="Hoje: 0 palavras"' not in abertura:
            falhas.append(f"passada 10: o livro novo não abriu no começo, com a conta zerada: {abertura!r}")
        if f'hoje: "Hoje: {PALAVRAS_DA_FRASE} de 50 palavras" campo=fechado' not in app.linha_com("hoje:"):
            falhas.append(f"passada 10: a meta não entrou ou a conta de hoje está errada: {app.linha_com('hoje:')!r}")
        troca = app.linha_com("troca de capítulo:")
        achado_troca = re.search(r"antes=(\d+) depois=(\d+) cursor=(\d+) rolável=(true|false)", troca)
        if achado_troca is None:
            falhas.append(f"passada 10: a interface não mediu a troca de capítulo: {troca!r}")
        else:
            antes_px, depois_px, cursor_pos, rolavel = achado_troca.groups()
            if int(antes_px) <= 200 or rolavel != "true":
                falhas.append(f"passada 10: a troca não partiu de um capítulo rolado para outro rolável: {troca!r}")
            elif int(depois_px) != 0 or int(cursor_pos) != 0:
                falhas.append(f"passada 10: trocar de capítulo não voltou ao início do texto: {troca!r}")
        if "onde guardado: capítulo=02-a-casa.md posição=7" not in app.linha_com("onde guardado:"):
            falhas.append(f"passada 10: {app.linha_com('onde guardado:')!r}")
        # Segunda janela: sem pasta na linha de comando, como pelo menu.
        app = App(binario, None, dados=pathlib.Path(dados))
        try:
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 10: sem pasta, o app não reabriu o último livro")
                return
        finally:
            app.encerrar()
        esperado = f'onde: capítulo=02-a-casa.md posição=7 hoje="Hoje: {PALAVRAS_DA_FRASE} de 50 palavras"'
        if esperado not in app.linha_com("onde:"):
            falhas.append(f"passada 10: não voltou ao capítulo, ao cursor e à conta de hoje: {app.linha_com('onde:')!r}")
        sobras = sorted(entrada.name for entrada in pasta.iterdir())
        if sobras != ["01-abertura.md", "02-a-casa.md", "estilo.yaml"]:
            falhas.append(f"passada 10: arquivos na pasta do livro: {sobras}")


def passada_do_capitulo_novo(binario: str, falhas: list[str]) -> None:
    print("passada 11: criar um capítulo pelo botão da lateral")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria:
        pasta = pathlib.Path(temporaria)
        original = montar_livro(pasta)
        estilo = (pasta / "estilo.yaml").read_bytes()
        app = App(binario, pasta, capitulo_novo=True)
        try:
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 11: a interface não chegou ao fim do roteiro")
                return
        finally:
            app.encerrar()
        novo = app.linha_com("capítulo novo:")
        esperado = (
            'sugestão="03-" atual=03-o-rio.md '
            "lista=01-abertura.md,02-a-casa.md,03-o-rio.md letras=0 campo=fechado"
        )
        if esperado not in novo:
            falhas.append(f"passada 11: o capítulo não foi criado, listado e aberto: {novo!r}")
        repetido = app.linha_com("capítulo repetido:")
        if "já existe" not in repetido or "lista=3" not in repetido:
            falhas.append(f"passada 11: o mesmo nome de novo não foi recusado: {repetido!r}")
        criado = pasta / "03-o-rio.md"
        if not criado.is_file() or criado.read_bytes() != b"":
            falhas.append("passada 11: o arquivo do capítulo novo não está vazio na pasta do livro")
        # Trocar de capítulo salvou a frase digitada no primeiro; o resto fica como estava.
        if (pasta / "01-abertura.md").read_bytes() != original + FRASE.encode():
            falhas.append("passada 11: a frase digitada no primeiro capítulo não foi salva antes de criar o novo")
        if (pasta / "02-a-casa.md").read_bytes() != SEGUNDO_CAPITULO or (pasta / "estilo.yaml").read_bytes() != estilo:
            falhas.append("passada 11: o segundo capítulo ou o estilo mudou")
        sobras = sorted(entrada.name for entrada in pasta.iterdir())
        if sobras != ["01-abertura.md", "02-a-casa.md", "03-o-rio.md", "estilo.yaml"]:
            falhas.append(f"passada 11: arquivos na pasta do livro: {sobras}")


def pontos_vermelhos(imagem: pathlib.Path) -> int:
    """Quantos pontos da fotografia são do vermelho do sublinhado do corretor.
    O traço é fino e suavizado: sobre o papel claro ele sai rosado, perto de
    (255, 150, 146). Conta-se só o vermelho cheio (250 ou mais): a borda
    colorida das letras, que o desenho de fonte para tela de cristal líquido
    deixa, é quase toda mais escura. O que sobra dela varia com a fonte, e
    por isso quem usa este número compara antes e depois."""
    saida = subprocess.run(
        [
            "magick",
            str(imagem),
            "-color-threshold",
            "sRGB(250,120,120)-sRGB(255,200,200)",
            "-format",
            "%[fx:int(mean*w*h+0.5)]",
            "info:",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return int(saida)


def passada_do_corretor(binario: str, captura: str | None, falhas: list[str]) -> None:
    print("passada 12: corretor ortográfico")
    if not FORA_DA_TELA or shutil.which("import") is None or shutil.which("magick") is None:
        falhas.append("passada 12: precisa do display virtual e do ImageMagick (import e magick) para fotografar a tela")
        return
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria, tempfile.TemporaryDirectory(
        prefix="md-novel-captura-"
    ) as capturas:
        pasta = pathlib.Path(temporaria)
        montar_livro(pasta)
        antes, depois = pathlib.Path(capturas) / "antes.png", pathlib.Path(capturas) / "depois.png"
        app = App(binario, pasta, corretor=True)
        try:
            # O roteiro espera uns segundos depois de cada linha: é a hora da fotografia.
            if app.esperar_linha("corretor: antes de digitar") is None:
                falhas.append("passada 12: a interface não chegou ao roteiro do corretor")
                return
            capturar_o_display_virtual(str(antes))
            if app.esperar_linha("corretor: depois de digitar") is None:
                falhas.append("passada 12: a interface não digitou as palavras erradas")
                return
            capturar_o_display_virtual(str(depois))
            # Com o png pedido, a fotografia das palavras sublinhadas fica ao lado dele.
            if captura is not None:
                base = pathlib.Path(captura)
                shutil.copyfile(depois, base.with_name(f"{base.stem}-corretor{base.suffix}"))
        finally:
            app.encerrar()
        avisos_com_dicionario = re.search(r"avisos=(\d+)", app.linha_com("livro:"))
        if "corretor: línguas=pt_BR aviso=não" not in app.linha_com("corretor: línguas"):
            falhas.append(f"passada 12: o dicionário pt_BR não foi carregado: {app.linha_com('corretor: línguas')!r}")
        vermelho_antes, vermelho_depois = pontos_vermelhos(antes), pontos_vermelhos(depois)
        print(f"  pontos vermelhos na tela: {vermelho_antes} antes, {vermelho_depois} depois")
        # O que conta é a diferença: a letra do livro deixa alguns pontos dessa
        # cor na tela (46 com a EB Garamond), e duas palavras sublinhadas somam
        # 74 com ela e 170 com a letra de reserva. Sem corretor, a diferença é zero.
        if vermelho_depois - vermelho_antes < 50:
            falhas.append(
                f"passada 12: as palavras erradas não ganharam sublinhado vermelho ({vermelho_antes} pontos antes, {vermelho_depois} depois)"
            )
        # Sem dicionário para a língua pedida: nada carregado, e o aviso na tela.
        app = App(binario, pasta, lingua_do_corretor="xx_XX")
        try:
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 12: com a língua sem dicionário a interface não chegou ao fim do roteiro")
                return
        finally:
            app.encerrar()
        if "corretor: línguas= aviso=sim" not in app.linha_com("corretor: línguas"):
            falhas.append(f"passada 12: sem dicionário o app não avisou: {app.linha_com('corretor: línguas')!r}")
        # Um aviso a mais do que com o dicionário (os de fonte que falta, se
        # houver, aparecem nas duas janelas).
        avisos_sem_dicionario = re.search(r"avisos=(\d+)", app.linha_com("livro:"))
        if (
            avisos_com_dicionario is None
            or avisos_sem_dicionario is None
            or int(avisos_sem_dicionario[1]) != int(avisos_com_dicionario[1]) + 1
        ):
            falhas.append(f"passada 12: o aviso do corretor não está na tela: {app.linha_com('livro:')!r}")


def passada_do_painel_de_estilo(binario: str, captura: str | None, falhas: list[str]) -> None:
    print("passada 13: mudar o estilo pelo painel")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria:
        pasta = pathlib.Path(temporaria)
        original = montar_livro(pasta)
        app = App(binario, pasta, painel_de_estilo=True)
        try:
            if app.esperar_linha("painel: opções=") is None:
                falhas.append("passada 13: a interface não chegou ao fim do roteiro do painel")
                return
            capturar_se_pedido(app, captura, "-estilo")
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 13: a interface não chegou ao fim do roteiro")
                return
        finally:
            app.encerrar()
        # O roteiro do painel leva segundos: o capítulo foi salvo no meio dele.
        if not app.linha_com("salvo:"):
            falhas.append("passada 13: o app não chegou a salvar o capítulo")
        aberto = app.linha_com("painel: aberto")
        esperado = 'aberto=true fonte="EB Garamond" tamanho=12pt opções=Texto do livro|Carta|Epígrafe|Separador antes[tamanho=16px alinhamento=justify]'
        if esperado not in aberto:
            falhas.append(f"passada 13: o painel não abriu com o estilo do livro: {aberto!r}")
        depois = app.linha_com("painel: texto do livro")
        # 14 pt são 18,67 px; a mudança aparece no texto sem reabrir nada.
        if "depois[tamanho=18.66" not in depois or "alinhamento=left]" not in depois or "Salvo" not in depois:
            falhas.append(f"passada 13: o texto não mudou na hora com o painel: {depois!r}")
        if "epígrafe tamanho=14 herdado=true itálico=true" not in app.linha_com("painel: epígrafe"):
            falhas.append(f"passada 13: o estilo nomeado não herdou o tamanho novo: {app.linha_com('painel: epígrafe')!r}")
        fim = app.linha_com("painel: opções=")
        if "opções=Texto do livro|Carta|Destaque|Epígrafe erro=" not in fim or "5000pt" not in fim or "linha" in fim:
            falhas.append(f"passada 13: criar e apagar estilo, ou o aviso do valor inválido: {fim!r}")
        gravado = (pasta / "estilo.yaml").read_text(encoding="utf-8")
        blocos = {
            nome: "".join(re.findall(rf"(?ms)^  {nome}:\n((?:    .*\n)*)", gravado))
            for nome in ("Destaque", "Epígrafe", "Separador")
        }
        if "\n  tamanho: 14pt\n" not in gravado or "\n  alinhamento: esquerda\n" not in gravado or "5000" in gravado:
            falhas.append(f"passada 13: o estilo.yaml não ficou com o texto do livro em 14pt à esquerda:\n{gravado}")
        if "negrito: true" not in blocos["Destaque"] or "  Separador:" in gravado:
            falhas.append(f"passada 13: o estilo novo ou o apagado não chegaram ao estilo.yaml:\n{gravado}")
        if "tamanho" in blocos["Epígrafe"] or "italico: true" not in blocos["Epígrafe"]:
            falhas.append(f"passada 13: a epígrafe deixou de herdar o tamanho no estilo.yaml:\n{gravado}")
        # O manuscrito: só a frase digitada, e mais nada na pasta.
        conferir_disco(pasta, original, falhas, "passada 13")


def passada_dos_paragrafos(binario: str, falhas: list[str]) -> None:
    print("passada 14: parágrafos como no Word e conversão dos sinais")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria:
        pasta = pathlib.Path(temporaria)
        montar_livro(pasta)
        # Uma quebra de cena logo no começo, onde a tela mostra, como o docx
        # convertido do autor guarda: um parágrafo só com `&nbsp;`.
        capitulo = pasta / "01-abertura.md"
        capitulo.write_bytes(capitulo.read_bytes().replace(PARAGRAFO.encode(), PARAGRAFO.encode() + b"&nbsp;\r\n\r\n", 1))
        # Uma fala como outros programas gravam, já no arquivo ao abrir.
        with capitulo.open("ab") as fim:
            fim.write(b'\\-- "Oi", disse.\r\n\r\n')
        # A quebra de cena não é palavra nem caractere: a conta daqui zera a linha só com `&nbsp;`.
        texto_ao_abrir = capitulo.read_bytes().decode()
        palavras_ao_abrir = contar_palavras(texto_ao_abrir)
        chars_ao_abrir = contar_caracteres(texto_ao_abrir)
        app = App(binario, pasta, paragrafos=True)
        try:
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 14: a interface não chegou ao fim do roteiro")
                return
        finally:
            app.encerrar()
        oferta = app.linha_com("oferta:")
        if (
            "Este capítulo tem 3 sinais escritos à moda antiga" not in oferta
            or 'botão="Converter" antes=true depois=true some=true' not in oferta
        ):
            falhas.append(f"passada 14: o app não ofereceu a conversão ao abrir, ou o botão não converteu: {oferta!r}")
        contagem = re.search(
            r'capítulo="Capítulo: ([\d.]+) palavras · ([\d.]+) caracteres?"', app.linha_com("contagem antes:")
        )
        if contagem is None or inteiro(contagem[1]) != palavras_ao_abrir or inteiro(contagem[2]) != chars_ao_abrir:
            falhas.append(
                f"passada 14: com uma quebra de cena no capítulo, a tela devia contar {palavras_ao_abrir} palavras e {chars_ao_abrir} caracteres: {app.linha_com('contagem antes:')!r}"
            )
        quebra = re.search(
            r"longe=hidden altura=(\d+) com-o-cursor=à-vista altura=(\d+) tudo-selecionado=hidden", app.linha_com("quebra de cena:")
        )
        # Em branco, mas ocupando a linha, como no Word; com o cursor, o texto aparece.
        if quebra is None or int(quebra[1]) < 15 or int(quebra[2]) < 15:
            falhas.append(f"passada 14: a quebra de cena (&nbsp;) não ficou em branco com a altura de uma linha, ou não apareceu com o cursor: {app.linha_com('quebra de cena:')!r}")
        medida = re.search(r"separadoras=(\d+) altura=(\S+) vão=(-?\d+)px", app.linha_com("parágrafos: separadoras"))
        # A linha em branco some, e um parágrafo encosta no outro.
        if medida is None or int(medida[1]) < 3 or medida[2] != "0" or abs(int(medida[3])) > 1:
            falhas.append(f"passada 14: a linha em branco entre parágrafos ainda ocupa espaço: {app.linha_com('parágrafos: separadoras')!r}")
        if 'enter fim=".\\n\\nNovo."' not in app.linha_com("parágrafos: enter"):
            falhas.append(f"passada 14: Enter não criou parágrafo com a linha em branco: {app.linha_com('parágrafos: enter')!r}")
        if 'backspace fim="al.Novo."' not in app.linha_com("parágrafos: backspace"):
            falhas.append(f"passada 14: Backspace no começo do parágrafo não juntou com o de cima: {app.linha_com('parágrafos: backspace')!r}")
        conversao = app.linha_com("converter:")
        esperado = 'antes="\\\\-- \\"Oi\\", disse." depois="— “Oi”, disse." desfeito="\\\\-- \\"Oi\\", disse."'
        if esperado not in conversao or "convertido: 3" not in app.linha_com("convertido:"):
            falhas.append(f"passada 14: converter ou desfazer: {conversao!r} {app.linha_com('convertido:')!r}")


def passada_dos_livros(binario: str, captura: str | None, falhas: list[str]) -> None:
    print("passada 15: vários livros, renomear e criar")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria, tempfile.TemporaryDirectory(
        prefix="md-novel-dados-"
    ) as dados:
        base = pathlib.Path(temporaria).resolve()
        livro_a, livro_b, novos = base / "livro-a", base / "livro-b", base / "novos"
        for pasta in (livro_a, livro_b, novos):
            pasta.mkdir()
        original = montar_livro(livro_a)
        (livro_b / "b1.md").write_bytes("# Bê\n\nTexto do outro livro.\n".encode())
        # O livro B já foi aberto antes: está na lista do app.
        registro = pathlib.Path(dados) / "dados" / "io.github.mateuscamp.md-novel"
        registro.mkdir(parents=True)
        (registro / "livros.txt").write_text(str(livro_b), encoding="utf-8")
        app = App(binario, livro_a, livros=True, dados=pathlib.Path(dados), onde_criar_livro=novos)
        try:
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 15: a interface não chegou ao fim do roteiro")
                return
            capturar_se_pedido(app, captura, "-livros")
        finally:
            app.encerrar()
        esperados = {
            "capítulo renomeado:": "atual=01 Início.md posição=12 lista=01 Início.md,02-a-casa.md",
            "F2:": "campo=02-a-casa",
            "menu:": "livro-a*,livro-b",
            "livro renomeado:": "nome=Livro A Renomeado capítulo=01 Início.md posição=12",
            "trocado:": "nome=livro-b capítulo=b1.md",
            "tirado:": "menu=livro-b*",
            "criado:": 'nome=Livro Novo capítulos=0 vazio=true estado=""',
            "menu no fim:": "Livro Novo*,livro-b",
        }
        for prefixo, esperado in esperados.items():
            if esperado not in app.linha_com(prefixo):
                falhas.append(f"passada 15: {prefixo} esperava {esperado!r}, veio {app.linha_com(prefixo)!r}")
        renomeado = base / "Livro A Renomeado"
        if sorted(entrada.name for entrada in base.iterdir()) != ["Livro A Renomeado", "livro-b", "novos"]:
            falhas.append(f"passada 15: pastas do teste: {sorted(entrada.name for entrada in base.iterdir())}")
        elif sorted(entrada.name for entrada in renomeado.iterdir()) != ["01 Início.md", "02-a-casa.md", "estilo.yaml"]:
            falhas.append(f"passada 15: no livro renomeado: {sorted(entrada.name for entrada in renomeado.iterdir())}")
        # A frase que o roteiro digitou é salva antes de o arquivo mudar de nome.
        elif (renomeado / "01 Início.md").read_bytes() != original + FRASE.encode():
            falhas.append("passada 15: o capítulo renomeado não tem os bytes do original com a frase digitada")
        if sorted(entrada.name for entrada in livro_b.iterdir()) != ["b1.md"]:
            falhas.append(f"passada 15: o livro tirado da lista mudou: {sorted(entrada.name for entrada in livro_b.iterdir())}")
        criado = novos / "Livro Novo"
        if not criado.is_dir() or any(criado.iterdir()):
            falhas.append("passada 15: o livro novo não é uma pasta vazia em novos/")
        lembrados = (registro / "livros.txt").read_text(encoding="utf-8").splitlines()
        if lembrados != [str(criado), str(livro_b)]:
            falhas.append(f"passada 15: a lista guardada dos livros: {lembrados}")


def ocorrencias(texto: str, termo: str) -> int:
    """Quantas vezes o termo aparece, sem diferenciar maiúscula nem acento:
    a regra de `crates/workspace/src/busca.rs`, refeita aqui pelo Unicode do
    Python para conferir a lista do app sem perguntar a ele."""

    def dobrar(valor: str) -> str:
        decomposto = unicodedata.normalize("NFD", valor.lower())
        return "".join(letra for letra in decomposto if unicodedata.category(letra) != "Mn")

    return dobrar(texto).count(dobrar(termo))


def passada_da_busca(binario: str, captura: str | None, falhas: list[str]) -> None:
    print("passada 16: buscar no livro inteiro")
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria:
        pasta = pathlib.Path(temporaria)
        original = montar_livro(pasta)
        app = App(binario, pasta, busca=True)
        try:
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 16: a interface não chegou ao fim do roteiro")
                return
            capturar_se_pedido(app, captura, "-busca")
        finally:
            app.encerrar()
        # A frase que o roteiro digita é salva antes de buscar.
        no_primeiro = ocorrencias((original + FRASE.encode()).decode(), "CAPITULO")
        no_segundo = ocorrencias(SEGUNDO_CAPITULO.decode(), "CAPITULO")
        total = no_primeiro + no_segundo
        esperados = {
            "busca aberta:": "campo=true capítulos=escondidos foco=desligado lateral=flex",
            "busca:": f'resumo="{total} achados em 2 capítulos" por-capítulo=Capítulo um={no_primeiro},Capítulo dois={no_segundo}',
            "achado na lista:": '"Outro capítulo." marcado="capítulo"',
            "achado aberto:": 'de=01-abertura.md para=02-a-casa.md seleção="capítulo" atual=true',
            "busca fechada:": "capítulos=à vista achados=escondidos",
        }
        if no_primeiro < 1 or no_segundo < 2:
            falhas.append(f"passada 16: o livro do teste devia ter o termo nos dois capítulos: {no_primeiro} e {no_segundo}")
        for prefixo, esperado in esperados.items():
            if esperado not in app.linha_com(prefixo):
                falhas.append(f"passada 16: {prefixo} esperava {esperado!r}, veio {app.linha_com(prefixo)!r}")
        # Buscar só lê: no disco, o que mudou foi a frase digitada.
        if (pasta / "01-abertura.md").read_bytes() != original + FRASE.encode() or (pasta / "02-a-casa.md").read_bytes() != SEGUNDO_CAPITULO:
            falhas.append("passada 16: a busca mudou algum capítulo no disco")
        sobras = sorted(entrada.name for entrada in pasta.iterdir())
        if sobras != ["01-abertura.md", "02-a-casa.md", "estilo.yaml"]:
            falhas.append(f"passada 16: arquivos na pasta do livro: {sobras}")


# Quanto o ponteiro se afasta da âncora: com a velocidade de `rolagem.ts`,
# uns 1.200 px por segundo.
AFASTAMENTO_PX = 150


def xdotool(*argumentos: str) -> str:
    return subprocess.run(["xdotool", *argumentos], capture_output=True, text=True, check=True, timeout=30).stdout


def passada_da_rolagem(binario: str, falhas: list[str]) -> None:
    print("passada 17: o botão do meio rola o texto e não cola")
    # O ponteiro é da tela inteira: na tela de verdade o teste mexeria no
    # mouse de quem está trabalhando.
    if not FORA_DA_TELA or shutil.which("xdotool") is None:
        falhas.append("passada 17: precisa do display virtual e do xdotool para apertar o botão do meio de verdade")
        return
    with tempfile.TemporaryDirectory(prefix="md-novel-teste-") as temporaria:
        pasta = pathlib.Path(temporaria)
        original = montar_livro(pasta)
        app = App(binario, pasta, rolagem=True)
        try:
            pronta = app.esperar_linha("rolagem pronta:")
            onde = re.search(r"x=(\d+) y=(\d+)", pronta or "")
            if onde is None:
                falhas.append(f"passada 17: a interface não disse onde clicar: {pronta!r}")
                return
            x, y = onde[1], onde[2]
            abaixo, acima = str(int(y) + AFASTAMENTO_PX), str(int(y) - AFASTAMENTO_PX)
            try:
                janela = xdotool("search", "--sync", "--onlyvisible", "--pid", str(app.processo.pid)).split()[0]
                # Sem gerenciador de janelas ninguém dá o foco à janela; o
                # autor clica numa janela com foco.
                xdotool("windowfocus", "--sync", janela)
                # 1: clique do meio e solta; o ponteiro desce; um clique comum para.
                xdotool("mousemove", "--window", janela, x, y, "click", "2", "sleep", "0.2",
                        "mousemove", "--window", janela, x, abaixo, "sleep", "1", "click", "1")
                if app.esperar_linha("rolagem 1:") is None:
                    falhas.append("passada 17: a interface não mediu a primeira rolagem")
                    return
                # 2: segura o botão do meio, arrasta para cima e solta.
                xdotool("mousemove", "--window", janela, x, y, "mousedown", "2", "sleep", "0.2",
                        "mousemove", "--window", janela, x, acima, "sleep", "0.8", "mouseup", "2")
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired, IndexError) as erro:
                falhas.append(f"passada 17: o xdotool não conseguiu apertar o botão: {erro}")
                return
            if app.esperar_linha("rolagem 2:") is None:
                falhas.append("passada 17: a interface não mediu a segunda rolagem")
                return
            if app.esperar_linha("foco:") is None:
                falhas.append("passada 17: a interface não chegou ao fim do roteiro")
                return
            if not app.linha_com("salvo:") and app.esperar_linha("salvo:") is None:
                falhas.append("passada 17: o app não chegou a salvar")
        finally:
            app.encerrar()
        esperados = {
            "rolagem 1:": ("abaixo", lambda rolou: rolou > 300),
            "rolagem 2:": ("acima", lambda rolou: rolou < -200),
        }
        for prefixo, (seta, rolou_bem) in esperados.items():
            linha = app.linha_com(prefixo)
            medida = re.search(
                r"rolou=(-?\d+) seta=(\S+) marca=(.+?) ativa=(\S+) colagens=(\d+) texto=(\S+) cursor=(\d+)", linha
            )
            if medida is None:
                falhas.append(f"passada 17: {prefixo} {linha!r}")
                continue
            rolou, vista, marca, ativa, colagens, texto, cursor = medida.groups()
            if not rolou_bem(int(rolou)) or vista != seta:
                falhas.append(f"passada 17: {prefixo} o texto não rolou para {seta}: {linha!r}")
            if marca != "à vista":
                falhas.append(f"passada 17: {prefixo} a âncora não apareceu onde o botão do meio foi apertado: {linha!r}")
            if ativa != "não":
                falhas.append(f"passada 17: {prefixo} a rolagem não parou: {linha!r}")
            if colagens != "0" or texto != "igual":
                falhas.append(f"passada 17: {prefixo} o botão do meio colou: {linha!r}")
            if cursor != "0":
                falhas.append(f"passada 17: {prefixo} o clique que parou a rolagem mexeu no cursor: {linha!r}")
        conferir_disco(pasta, original, falhas, "passada 17")


def passada_dos_projetos(binario: str, captura: str | None, falhas: list[str]) -> None:
    print("passada 18: Livro/Projeto, abas e duas janelas")
    with tempfile.TemporaryDirectory(prefix="md-novel-projetos-") as temporaria:
        base = pathlib.Path(temporaria)
        livro = base / "livro"
        livro.mkdir()
        original = montar_livro(livro)
        (livro / "Ignorada").mkdir()
        (livro / "Ignorada" / "nota.md").write_text("Não é capítulo.", encoding="utf-8")
        apoio = base / "apoio"
        (apoio / "Pesquisa").mkdir(parents=True)
        (apoio / "Revisão").mkdir()
        (apoio / "Vazia").mkdir()
        nota = b"\xef\xbb\xbf# Pesquisa\r\n\r\nMaterial de apoio.\r\n"
        (apoio / "Pesquisa" / "nota.md").write_bytes(nota)
        (apoio / "Revisão" / "nota.md").write_text("# Revisão\n\nOutra nota.\n", encoding="utf-8")
        dados = base / "perfil"
        registro = dados / "dados" / "io.github.mateuscamp.md-novel"
        (registro / "projetos").mkdir(parents=True)
        (registro / "projetos" / "livros.txt").write_text(str(apoio), encoding="utf-8")
        app = App(binario, livro, dados=dados, projetos=True)
        try:
            if app.esperar_linha("projetos: árvore e abas prontas") is None:
                falhas.append("passada 18: árvore e abas não completaram o roteiro")
                return
            capturar_se_pedido(app, captura, "-projeto")
            if app.esperar_linha("projetos: duas janelas concluídas") is None:
                falhas.append("passada 18: duas janelas não completaram o roteiro")
                return
        finally:
            app.encerrar()
        for marcador in ["projetos: livro plano=true", "projetos: última aba fechada=true", "projetos: abas cursor=true desfazer=true", "projetos: árvore=true homônimos=true", "projetos: documento criado=true", "projetos: filho salvou", "projetos: duas janelas concluídas independente=true"]:
            if not any(marcador in linha for linha in app.linhas):
                falhas.append(f"passada 18: faltou {marcador!r}")
        if (livro / "01-abertura.md").read_bytes() != original + FRASE.encode():
            falhas.append("passada 18: texto do livro foi perdido na troca de modo/janela")
        if (apoio / "Pesquisa" / "nota.md").read_bytes() != nota + b" Apoio editado. Pela segunda janela.":
            falhas.append("passada 18: edição do apoio ou formato BOM/CRLF não foi preservado")
        if (registro / "livros.txt").read_text().splitlines() != [str(livro)]:
            falhas.append("passada 18: lista de livros misturou projetos")
        if (registro / "projetos" / "livros.txt").read_text().splitlines() != [str(apoio)]:
            falhas.append("passada 18: lista de projetos misturou livros")
        if (apoio / "estilo.yaml").exists():
            falhas.append("passada 18: o projeto ganhou estilo sem pedido")
        criado = apoio / "Vazia" / "Nova nota.md"
        if not criado.is_file() or criado.read_bytes() != b"":
            falhas.append("passada 18: Novo documento não criou um Markdown vazio na pasta selecionada")


def reexecutar_fora_da_tela(argumentos: list[str]) -> int:
    """Roda este mesmo teste dentro de um display virtual. O WebKitGTK usa o
    X11 dele, com desenho por software, e nada aparece na tela."""
    ambiente = {
        chave: valor
        for chave, valor in os.environ.items()
        if chave not in ("WAYLAND_DISPLAY", "HYPRLAND_INSTANCE_SIGNATURE")
    }
    ambiente.update(
        GDK_BACKEND="x11",
        LIBGL_ALWAYS_SOFTWARE="1",
        WEBKIT_DISABLE_DMABUF_RENDERER="1",
        MD_NOVEL_TESTE_FORA_DA_TELA="1",
    )
    comando = ["xvfb-run", "--auto-servernum", "--server-args=-screen 0 1200x900x24"]
    # As opções passam como estão; binário e png viram caminho inteiro.
    absolutos = [
        argumento if argumento.startswith("--") else str(pathlib.Path(argumento).resolve())
        for argumento in argumentos
    ]
    comando += [sys.executable, "-I", "-B", str(pathlib.Path(__file__).resolve()), *absolutos]
    return subprocess.run(comando, env=ambiente, check=False).returncode


def principal() -> int:
    opcoes = [argumento for argumento in sys.argv[1:] if argumento.startswith("--")]
    argumentos = [argumento for argumento in sys.argv[1:] if not argumento.startswith("--")]
    so_a_passada = None
    for opcao in opcoes:
        escolhida = re.fullmatch(r"--passada=([1-9]|1[0-8])", opcao)
        if escolhida is not None:
            so_a_passada = int(escolhida[1])
        elif opcao != "--na-tela":
            print(f"opção desconhecida: {opcao!r}; as opções são --na-tela e --passada=N, com N de 1 a 18")
            return 2
    na_tela = "--na-tela" in sys.argv[1:]
    if not argumentos:
        print(__doc__)
        return 2
    if not na_tela and not FORA_DA_TELA:
        if shutil.which("xvfb-run") is None:
            print("sem xvfb-run: instale o Xvfb ou passe --na-tela para abrir a janela na sua tela")
            return 2
        return reexecutar_fora_da_tela([*opcoes, *argumentos])
    binario = argumentos[0]
    captura = argumentos[1] if len(argumentos) > 1 else None
    falhas: list[str] = []
    passadas = [
        lambda: passada_do_salvamento_automatico(binario, falhas),
        lambda: passada_de_fechar_a_janela(binario, falhas),
        lambda: passada_de_exportar(binario, captura, falhas),
        lambda: passada_do_tema_escuro(binario, captura, falhas),
        lambda: passada_do_modo_foco(binario, captura, falhas),
        lambda: passada_da_escolha_de_tema(binario, falhas),
        lambda: passada_de_criar_o_estilo(binario, falhas),
        lambda: passada_do_conforto(binario, falhas),
        lambda: passada_da_escrita(binario, falhas),
        lambda: passada_da_sessao(binario, falhas),
        lambda: passada_do_capitulo_novo(binario, falhas),
        lambda: passada_do_corretor(binario, captura, falhas),
        lambda: passada_do_painel_de_estilo(binario, captura, falhas),
        lambda: passada_dos_paragrafos(binario, falhas),
        lambda: passada_dos_livros(binario, captura, falhas),
        lambda: passada_da_busca(binario, captura, falhas),
        lambda: passada_da_rolagem(binario, falhas),
        lambda: passada_dos_projetos(binario, captura, falhas),
    ]
    for numero, passada in enumerate(passadas, start=1):
        if so_a_passada is None or so_a_passada == numero:
            passada()
    for falha in falhas:
        print(f"FALHOU: {falha}")
    resultado = "reprovado" if falhas else "aprovado"
    print("teste funcional:", resultado if so_a_passada is None else f"{resultado} (só a passada {so_a_passada})")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(principal())
