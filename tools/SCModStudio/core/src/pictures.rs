//! The game's pictures, for the Studio's previews: their names (game\images\..., loose and in the game's .rpa
//! archives) and one picture's bytes, read into memory. Nothing is written or copied: a preview shows the game's
//! picture by reference, as the game itself would load it.
use std::collections::BTreeSet;
use std::fs;
use std::path::{Path, PathBuf};

use crate::profiles::Profile;
use crate::project::StudioError;
use crate::rpa;

const KINDS: [&str; 4] = ["png", "webp", "jpg", "jpeg"];

fn is_picture(name: &str) -> bool {
    name.rsplit_once('.').map(|(_, ext)| KINDS.iter().any(|k| ext.eq_ignore_ascii_case(k))).unwrap_or(false)
}

fn archives(game: &Path) -> Vec<PathBuf> {
    let mut out: Vec<PathBuf> = fs::read_dir(game)
        .map(|d| {
            d.filter_map(|e| e.ok().map(|e| e.path()))
                .filter(|p| p.is_file() && p.extension().map(|x| x.eq_ignore_ascii_case("rpa")).unwrap_or(false))
                .collect()
        })
        .unwrap_or_default();
    out.sort();
    out
}

fn loose(dir: &Path, prefix: &str, out: &mut BTreeSet<String>) {
    let Ok(entries) = fs::read_dir(dir) else { return };
    for e in entries.flatten() {
        let name = format!("{}/{}", prefix, e.file_name().to_string_lossy());
        match e.file_type() {
            Ok(t) if t.is_dir() => loose(&e.path(), &name, out),
            Ok(t) if t.is_file() && is_picture(&name) => {
                out.insert(name);
            }
            _ => {}
        }
    }
}

/// The game's pictures under images/, loose and in its archives, sorted, each once. An archive that can't be read
/// is passed over.
pub fn list(profile: &Profile) -> Vec<String> {
    let game = profile.folder.join("game");
    let mut out = BTreeSet::new();
    loose(&game.join("images"), "images", &mut out);
    for a in archives(&game) {
        if let Ok(idx) = rpa::index(&a) {
            out.extend(idx.into_keys().filter(|n| n.starts_with("images/") && is_picture(n)));
        }
    }
    out.into_iter().collect()
}

fn checked(name: &str) -> Option<String> {
    // a name inside the game folder: forward slashes, no drive, no root, no . or .. parts, a picture
    let n = name.replace('\\', "/");
    let ok = !n.starts_with('/')
        && !n.contains(':')
        && n.split('/').all(|part| !part.is_empty() && part != "." && part != "..")
        && is_picture(&n);
    ok.then_some(n)
}

/// One of the mod's own pictures (assets\<id>\<name>, the id being the folder's name), for the preview beside the
/// game's.
pub fn mod_picture(mod_folder: &Path, name: &str) -> Result<Vec<u8>, StudioError> {
    let missing = || StudioError { message: format!("the mod has no picture assets/.../{} yet", name) };
    let id = mod_folder.file_name().ok_or_else(missing)?;
    file_under(&mod_folder.join("assets").join(id), name).map_err(|_| missing())
}

/// A picture file under a folder (a mod's assets, a rig folder), by a name with / between its parts: no root, no
/// drive, no . or .. parts, a picture's extension.
pub fn file_under(root: &Path, name: &str) -> Result<Vec<u8>, StudioError> {
    let missing = || StudioError { message: format!("there is no picture {} in {}", name, root.display()) };
    let n = checked(name).ok_or_else(missing)?;
    fs::read(n.split('/').fold(root.to_path_buf(), |p, part| p.join(part))).map_err(|_| missing())
}

/// One of the game's pictures, its bytes in memory: the loose file first (as the game loads it), then the archives.
pub fn read(profile: &Profile, name: &str) -> Result<Vec<u8>, StudioError> {
    let missing = || StudioError { message: format!("the game has no picture {}", name) };
    let n = checked(name).ok_or_else(missing)?;
    let game = profile.folder.join("game");
    let path = n.split('/').fold(game.clone(), |p, part| p.join(part));
    if path.is_file() {
        return fs::read(&path).map_err(|e| StudioError { message: format!("{} can't be read: {}", name, e) });
    }
    for a in archives(&game) {
        if let Ok(idx) = rpa::index(&a) {
            if let Some(e) = idx.get(&n) {
                return rpa::read(&a, e).map_err(|e| StudioError { message: format!("{} can't be read: {:?}", name, e) });
            }
        }
    }
    Err(missing())
}
