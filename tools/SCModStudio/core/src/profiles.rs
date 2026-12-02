//! Game profiles: the game folders the user adds. A folder is a Ren'Py game when it has game\ and renpy\ and a
//! program beside them. The Studio never writes inside one (inside_game).
use std::fs;
use std::path::{Component, Path, PathBuf, Prefix};

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Profile {
    pub id: String,
    pub name: String,
    pub folder: PathBuf,
    pub exe: PathBuf,
}

const FILE: &str = "profiles.json";

/// The game in this folder, if it is one: its program is the .exe beside game\ and renpy\ (the one with a .py of
/// the same name when there are several, as Ren'Py ships them).
pub fn detect(folder: &Path) -> Option<Profile> {
    if !folder.join("game").is_dir() || !folder.join("renpy").is_dir() {
        return None;
    }
    let mut exes: Vec<PathBuf> = fs::read_dir(folder)
        .ok()?
        .filter_map(|e| e.ok().map(|e| e.path()))
        .filter(|p| p.is_file() && p.extension().map(|x| x.eq_ignore_ascii_case("exe")).unwrap_or(false))
        .collect();
    exes.sort();
    let exe = exes
        .iter()
        .find(|p| p.with_extension("py").is_file())
        .or_else(|| exes.iter().find(|p| !p.file_stem().unwrap().to_string_lossy().ends_with("-32")))
        .or(exes.first())?
        .clone();
    let name = exe.file_stem()?.to_string_lossy().to_string();
    Some(Profile { id: name.to_lowercase(), name, folder: folder.to_path_buf(), exe })
}

/// The saved profiles; none when the file is missing or can't be read.
pub fn load(config: &Path) -> Vec<Profile> {
    fs::read(config.join(FILE)).ok().and_then(|b| serde_json::from_slice(&b).ok()).unwrap_or_default()
}

pub fn save(config: &Path, profiles: &[Profile]) -> std::io::Result<()> {
    fs::create_dir_all(config)?;
    let text = serde_json::to_string_pretty(profiles).map_err(std::io::Error::other)?;
    let tmp = config.join(format!("{}.new", FILE));
    fs::write(&tmp, text + "\n")?;
    fs::rename(tmp, config.join(FILE))
}

fn prefix(p: std::path::PrefixComponent) -> String {
    // a drive or a share the same way whether written plainly or as \\?\ (what canonicalize gives)
    match p.kind() {
        Prefix::Disk(d) | Prefix::VerbatimDisk(d) => format!("{}:", (d as char).to_ascii_lowercase()),
        Prefix::UNC(server, share) | Prefix::VerbatimUNC(server, share) => {
            format!(r"\\{}\{}", server.to_string_lossy(), share.to_string_lossy()).to_lowercase()
        }
        _ => p.as_os_str().to_string_lossy().to_lowercase(),
    }
}

fn plain(p: &Path) -> Vec<String> {
    // the path's parts, absolute, with . and .. worked out, without asking the disk (it may not exist yet);
    // compared without case, as Windows does
    let abs = std::path::absolute(p).unwrap_or_else(|_| p.to_path_buf());
    let mut out: Vec<String> = Vec::new();
    for c in abs.components() {
        match c {
            Component::Prefix(x) => out.push(prefix(x)),
            Component::CurDir => {}
            Component::ParentDir => {
                if out.len() > 2 {
                    out.pop();
                }
            }
            other => out.push(other.as_os_str().to_string_lossy().to_lowercase()),
        }
    }
    out
}

fn real(p: &Path) -> PathBuf {
    // the path with its links and junctions followed: the nearest folder that exists, resolved on disk, and the rest
    // as written
    let abs = std::path::absolute(p).unwrap_or_else(|_| p.to_path_buf());
    let mut rest = Vec::new();
    let mut at = abs.as_path();
    loop {
        if let Ok(r) = fs::canonicalize(at) {
            return rest.iter().rev().fold(r, |acc, part: &&std::ffi::OsStr| acc.join(part));
        }
        match (at.parent(), at.file_name()) {
            (Some(parent), Some(name)) => {
                rest.push(name);
                at = parent;
            }
            _ => return abs.clone(),
        }
    }
}

fn below(p: &[String], g: &[String]) -> bool {
    p.len() >= g.len() && p[..g.len()] == g[..]
}

/// True when this path is a game folder or anything below it: a profile's (as written, or with links followed), or
/// any folder above it that is a game on disk (one the user hasn't added yet).
pub fn inside_game(path: &Path, profiles: &[Profile]) -> bool {
    let resolved = real(path);
    let forms = [plain(path), plain(&resolved)];
    let in_profile = profiles.iter().any(|g| {
        let games = [plain(&g.folder), plain(&real(&g.folder))];
        forms.iter().any(|p| games.iter().any(|g| below(p, g)))
    });
    in_profile || resolved.ancestors().any(|a| a.is_dir() && detect(a).is_some())
}
