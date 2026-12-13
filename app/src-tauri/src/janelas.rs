//! Sessões por janela, serializadas pelo adaptador para duas janelas nunca
//! conferirem o mesmo arquivo e publicarem simultaneamente (ADR 0004).
use crate::sessao::Sessao;
use std::collections::{HashMap, HashSet};

#[derive(Default)]
pub struct Janelas {
    sessoes: HashMap<String, Sessao>,
    fechando: HashSet<String>,
}

impl Janelas {
    pub fn sessao(&mut self, rotulo: &str) -> &mut Sessao {
        self.sessoes.entry(rotulo.to_owned()).or_default()
    }
    pub fn consultar(&self, rotulo: &str) -> &Sessao {
        self.sessoes
            .get(rotulo)
            .expect("sessão registrada ao criar a guarda")
    }
    pub fn pedir_fechamento(&mut self, rotulo: &str) -> bool {
        !self.fechando.insert(rotulo.to_owned())
    }
    pub fn remover(&mut self, rotulo: &str) {
        self.sessoes.remove(rotulo);
        self.fechando.remove(rotulo);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::sessao::Modo;
    use std::fs;

    #[test]
    fn duas_janelas_tem_pastas_e_fechamento_independentes() {
        let livro = tempfile::tempdir().expect("livro");
        let apoio = tempfile::tempdir().expect("apoio");
        fs::write(livro.path().join("01.md"), "livro").expect("livro");
        fs::write(apoio.path().join("01.md"), "apoio").expect("apoio");
        let mut janelas = Janelas::default();
        janelas
            .sessao("main")
            .abrir_pasta(livro.path())
            .expect("abrir");
        janelas.sessao("main").abrir_capitulo("01.md").expect("ler");
        janelas.sessao("janela-1").selecionar_modo(Modo::Projeto);
        janelas
            .sessao("janela-1")
            .abrir_pasta(apoio.path())
            .expect("abrir apoio");
        assert_eq!(janelas.sessao("main").modo(), Modo::Livro);
        janelas
            .sessao("main")
            .salvar_capitulo("01.md", "livro editado")
            .expect("salvar");
        assert_eq!(
            fs::read_to_string(apoio.path().join("01.md")).expect("apoio"),
            "apoio"
        );
        assert!(!janelas.pedir_fechamento("main"));
        assert!(!janelas.pedir_fechamento("janela-1"));
        assert!(janelas.pedir_fechamento("main"));
        janelas.remover("janela-1");
        assert!(janelas.sessao("main").pasta().is_some());
    }

    #[test]
    fn duas_janelas_no_mesmo_documento_detectam_conflito() {
        let pasta = tempfile::tempdir().expect("pasta");
        fs::write(pasta.path().join("01.md"), "original").expect("texto");
        let mut janelas = Janelas::default();
        for rotulo in ["main", "janela-1"] {
            janelas
                .sessao(rotulo)
                .abrir_pasta(pasta.path())
                .expect("abrir");
            janelas.sessao(rotulo).abrir_capitulo("01.md").expect("ler");
        }
        janelas
            .sessao("main")
            .salvar_capitulo("01.md", "primeira")
            .expect("salvar");
        let erro = janelas
            .sessao("janela-1")
            .salvar_capitulo("01.md", "segunda")
            .expect_err("conflito");
        assert_eq!(erro.codigo, "mudou-por-fora");
        assert_eq!(
            fs::read_to_string(pasta.path().join("01.md")).expect("texto"),
            "primeira"
        );
    }
}
