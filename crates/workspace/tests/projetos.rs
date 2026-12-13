use std::fs;
use workspace::{Gravacao, Livro};

#[test]
fn documento_novo_e_renomeado_continua_na_subpasta_sem_sobrescrever() {
    let raiz = tempfile::tempdir().expect("raiz");
    fs::create_dir(raiz.path().join("Apoio")).expect("pasta");
    let projeto = Livro::abrir_projeto(raiz.path()).expect("projeto");
    let nome = projeto.criar_documento("Apoio", "Nota").expect("criar");
    assert_eq!(nome, "Apoio/Nota.md");
    projeto
        .ler_capitulo(&nome)
        .expect("ler")
        .salvar("Anotação.")
        .expect("salvar");
    assert!(projeto.criar_documento("Apoio", "Nota").is_err());
    assert!(projeto.criar_documento("../fora", "Nota").is_err());
    let novo = projeto
        .renomear_capitulo(&nome, "Revisão")
        .expect("renomear");
    assert_eq!(novo, "Apoio/Revisão.md");
    assert_eq!(
        fs::read_to_string(raiz.path().join(novo)).expect("ler"),
        "Anotação."
    );
}

#[test]
fn livro_ignora_subpastas_e_projeto_le_documentos_aninhados() {
    let pasta = tempfile::tempdir().expect("pasta");
    fs::create_dir_all(pasta.path().join("Pesquisa/Fontes")).expect("pastas");
    fs::create_dir(pasta.path().join("Vazia")).expect("vazia");
    fs::create_dir(pasta.path().join(".obsidian")).expect("oculta");
    for nome in [
        "01.md",
        "Pesquisa/nota.md",
        "Pesquisa/Fontes/nota.MD",
        ".obsidian/segredo.md",
    ] {
        fs::write(pasta.path().join(nome), b"\xef\xbb\xbfApoio.\r\n").expect("arquivo");
    }
    fs::write(pasta.path().join("Pesquisa/foto.png"), b"imagem").expect("imagem");
    let livro = Livro::abrir(pasta.path()).expect("livro");
    assert_eq!(livro.capitulos().expect("capítulos"), ["01.md"]);
    let projeto = Livro::abrir_projeto(pasta.path()).expect("projeto");
    assert_eq!(
        projeto.capitulos().expect("documentos"),
        ["01.md", "Pesquisa/Fontes/nota.MD", "Pesquisa/nota.md"]
    );
    assert_eq!(
        projeto.pastas().expect("pastas"),
        ["Pesquisa", "Pesquisa/Fontes", "Vazia"]
    );
    let mut nota = projeto.ler_capitulo("Pesquisa/nota.md").expect("ler");
    assert_eq!(
        nota.salvar("Apoio.\n").expect("sem mudança"),
        Gravacao::SemMudanca
    );
    nota.salvar("Apoio.\nMais.\n").expect("salvar");
    assert_eq!(
        fs::read(pasta.path().join("Pesquisa/nota.md")).expect("bytes"),
        b"\xef\xbb\xbfApoio.\r\nMais.\r\n"
    );
    assert!(projeto.ler_capitulo("../fora.md").is_err());
    assert!(projeto.ler_capitulo("Pesquisa/../01.md").is_err());
    assert!(projeto.ler_capitulo("Pesquisa/foto.png").is_err());
    assert!(livro.ler_capitulo("Pesquisa/nota.md").is_err());
}

#[cfg(unix)]
#[test]
fn projeto_nao_segue_links_nem_salva_se_uma_pasta_virou_link() {
    use std::os::unix::fs::symlink;
    let raiz = tempfile::tempdir().expect("raiz");
    let fora = tempfile::tempdir().expect("fora");
    fs::create_dir(raiz.path().join("Apoio")).expect("pasta");
    fs::write(raiz.path().join("Apoio/nota.md"), "original").expect("nota");
    fs::write(fora.path().join("nota.md"), "original").expect("fora");
    symlink(fora.path(), raiz.path().join("Externo")).expect("link pasta");
    symlink(raiz.path(), raiz.path().join("Apoio/ciclo")).expect("ciclo");
    symlink(fora.path().join("nota.md"), raiz.path().join("link.md")).expect("link arquivo");
    let projeto = Livro::abrir_projeto(raiz.path()).expect("projeto");
    assert_eq!(projeto.capitulos().expect("lista"), ["Apoio/nota.md"]);
    let mut nota = projeto.ler_capitulo("Apoio/nota.md").expect("ler");
    fs::rename(raiz.path().join("Apoio"), raiz.path().join("Antes")).expect("mover");
    symlink(fora.path(), raiz.path().join("Apoio")).expect("substituir");
    assert!(nota.salvar("alterado").is_err());
    assert_eq!(
        fs::read_to_string(fora.path().join("nota.md")).expect("fora"),
        "original"
    );
}
