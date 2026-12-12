//! A mod's fill pictures (rigs stage 2) packed for its zip: every fill a rig's cuts name, in `<mod id>_fills.rpa` in the
//! mod's folder, named by its path from there (as the kit finds it beside the rig's skin). Export the hole's working
//! files (`_hole`, `_start`) and fills no cut names go nowhere. Made new each time; never written into an archive the
//! modder made.
use std::path::{Path, PathBuf};

use crate::project::StudioError;
use crate::rpa;

fn err(m: String) -> StudioError {
    StudioError { message: m }
}

// the fill pictures a rig's cuts name (skin.json "cuts": {"bones": {bone: {"fill": path}}} or 1.4.5's "fills": {picture:
// {bone: {"fill": path}}}), and (part 2) its pieces' art ("pieces": [{"art": {picture: {"file": path}}}]), beside its
// skin; a path
// that leaves the rig folder, or a file that isn't there, is left out (the kit falls back to its built-in fill). A fill
// no cut names any more (left over after Built-in was chosen again) never goes in.
fn rig_fills(rig: &Path, rel: &str, out: &mut Vec<(String, PathBuf)>) {
    let Ok(text) = std::fs::read(rig.join("skin.json")) else { return };
    let Ok(skin) = serde_json::from_slice::<serde_json::Value>(&text) else { return };
    // "bones" (1.4.0: fills in each bone's entry) and "fills" (1.4.5: {picture: {bone: {"fill": path}}})
    let mut entries: Vec<&serde_json::Value> = Vec::new();
    if let Some(bones) = skin["cuts"]["bones"].as_object() {
        entries.extend(bones.values());
    }
    if let Some(fills) = skin["cuts"]["fills"].as_object() {
        for bones in fills.values() {
            if let Some(bones) = bones.as_object() {
                entries.extend(bones.values());
            }
        }
    }
    // (1.4.5 part 2) each piece's art: {"pieces": [{"art": {picture: {"file": path}}}]}
    let mut arts: Vec<&serde_json::Value> = Vec::new();
    if let Some(pieces) = skin["cuts"]["pieces"].as_array() {
        for p in pieces {
            if let Some(art) = p["art"].as_object() {
                arts.extend(art.values());
            }
        }
    }
    let named = entries.iter().filter_map(|e| e["fill"].as_str()).chain(arts.iter().filter_map(|e| e["file"].as_str()));
    for fill in named {
        // a PSD is a working file: never packed, even named
        if fill.to_ascii_lowercase().ends_with(".psd") {
            continue;
        }
        let parts: Vec<&str> = fill.split(['/', '\\']).collect();
        if fill.is_empty() || fill.starts_with(['/', '\\']) || fill.contains(':')
            || parts.iter().any(|p| p.is_empty() || *p == "." || *p == "..") {
            continue;
        }
        let path = parts.iter().fold(rig.to_path_buf(), |p, s| p.join(s));
        let name = format!("{}{}", rel, parts.join("/"));
        if path.is_file() && !out.iter().any(|(n, _)| *n == name) {
            out.push((name, path));
        }
    }
}

fn walk(dir: &Path, rel: &str, out: &mut Vec<(String, PathBuf)>) {
    if dir.join("skin.json").is_file() && dir.join("skeleton.json").is_file() {
        rig_fills(dir, rel, out);
    }
    let Ok(rd) = std::fs::read_dir(dir) else { return };
    // real folders only: a link (a junction, a symlink) could leave the mod or loop
    let mut subs: Vec<_> = rd.flatten().filter(|e| e.file_type().is_ok_and(|t| t.is_dir() && !t.is_symlink())).collect();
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
