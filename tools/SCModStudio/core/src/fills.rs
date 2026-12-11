//! A mod's fill pictures (rigs stage 2) packed for its zip: every rig's `fill\<bone>.png` in `<mod id>_fills.rpa` in the
//! mod's folder, named by its path from there (as the kit finds it beside the rig's skin). Export the hole's working
//! files (`_hole`, `_start`) never go in. Made new each time; never written into an archive the modder made.
use std::path::{Path, PathBuf};

use crate::project::StudioError;
use crate::rpa;

fn err(m: String) -> StudioError {
    StudioError { message: m }
}

// a rig folder's fill pictures (fill\<name>.png, not the working files or ones being written)
fn rig_fills(rig: &Path, rel: &str, out: &mut Vec<(String, PathBuf)>) {
    let Ok(rd) = std::fs::read_dir(rig.join("fill")) else { return };
    for e in rd.flatten() {
        let name = e.file_name().to_string_lossy().into_owned();
        let low = name.to_ascii_lowercase();
        if !low.ends_with(".png") || low.starts_with('.') || low.ends_with("_hole.png") || low.ends_with("_start.png") {
            continue;
        }
        if e.path().is_file() {
            out.push((format!("{}fill/{}", rel, name), e.path()));
        }
    }
}

fn walk(dir: &Path, rel: &str, out: &mut Vec<(String, PathBuf)>) {
    if dir.join("skin.json").is_file() && dir.join("skeleton.json").is_file() {
        rig_fills(dir, rel, out);
    }
    let Ok(rd) = std::fs::read_dir(dir) else { return };
    let mut subs: Vec<_> = rd.flatten().filter(|e| e.path().is_dir()).collect();
    subs.sort_by_key(|e| e.file_name());
    for e in subs {
        let name = e.file_name().to_string_lossy().into_owned();
        if name.starts_with('.') || name == "mod_logs" || name == "__pycache__" || name == "fill" {
            continue;
        }
        walk(&e.path(), &format!("{}{}/", rel, name), out);
    }
}

/// The mod's fills archive written (`<mod id>_fills.rpa`, its path), or None when the mod has no fill (an old one
/// removed).
pub fn fills_archive(mod_folder: &Path, mod_id: &str) -> Result<Option<PathBuf>, StudioError> {
    let path = mod_folder.join(format!("{}_fills.rpa", mod_id));
    let mut found = Vec::new();
    walk(mod_folder, "", &mut found);
    found.sort();
    if found.is_empty() {
        return match std::fs::remove_file(&path) {
            Err(e) if e.kind() != std::io::ErrorKind::NotFound =>
                Err(err(format!("{} couldn't be removed: {}", path.display(), e))),
            _ => Ok(None),
        };
    }
    let mut files = Vec::new();
    for (name, p) in found {
        let bytes = std::fs::read(&p).map_err(|e| err(format!("{} couldn't be read: {}", p.display(), e)))?;
        files.push((name, bytes));
    }
    rpa::write(&path, &files).map_err(|e| err(format!("{} couldn't be written: {}", path.display(), e)))?;
    Ok(Some(path))
}
