//! A árvore do projeto (ADR 0004). Caminhos relativos são identidades vindas
//! desta enumeração, nunca caminhos arbitrários recebidos da página.

use std::fs;
use std::path::{Component, Path};

use crate::ErroWorkspace;

pub(crate) struct Arvore {
    pub documentos: Vec<String>,
    pub pastas: Vec<String>,
}

pub(crate) fn enumerar(raiz: &Path) -> Result<Arvore, ErroWorkspace> {
    let mut arvore = Arvore {
        documentos: Vec::new(),
        pastas: Vec::new(),
    };
    let mut pendentes = vec![String::new()];
    while let Some(relativa) = pendentes.pop() {
        conferir(raiz, &relativa)?;
        for entrada in fs::read_dir(raiz.join(&relativa))? {
            let entrada = entrada?;
            let Ok(nome) = entrada.file_name().into_string() else {
                continue;
            };
            if nome.starts_with('.') {
                continue;
            }
            let tipo = entrada.file_type()?;
            let caminho = if relativa.is_empty() {
                nome.clone()
            } else {
                format!("{relativa}/{nome}")
            };
            if tipo.is_dir() {
                arvore.pastas.push(caminho.clone());
                pendentes.push(caminho);
            } else if tipo.is_file()
                && Path::new(&nome)
                    .extension()
                    .is_some_and(|ext| ext.eq_ignore_ascii_case("md"))
            {
                arvore.documentos.push(caminho);
            }
        }
    }
    arvore.documentos.sort();
    arvore.pastas.sort();
    Ok(arvore)
}

/// Reconfere cada componente antes de ler/gravar: uma pasta enumerada pode
/// ter virado link desde a abertura. Não segue nem links internos, evitando ciclos.
pub(crate) fn conferir(raiz: &Path, relativo: &str) -> Result<(), ErroWorkspace> {
    let recusar = || ErroWorkspace::CapituloDesconhecido {
        nome: relativo.to_owned(),
    };
    if fs::symlink_metadata(raiz)?.file_type().is_symlink() {
        return Err(recusar());
    }
    let mut caminho = raiz.to_owned();
    for parte in Path::new(relativo).components() {
        let Component::Normal(nome) = parte else {
            return Err(recusar());
        };
        caminho.push(nome);
        if fs::symlink_metadata(&caminho)?.file_type().is_symlink() {
            return Err(recusar());
        }
    }
    Ok(())
}
