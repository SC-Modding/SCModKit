//! The Rigs section: a rig folder (skeleton.json, skin.json, its studio.json with the picture's path) opened, made,
//! checked and saved through the sidecar (scmk_rig_project.py), never inside a game folder; and the rig's picture
//! read by reference, from the game or from the rig folder, in memory.
use std::path::Path;

use serde_json::{json, Value};

use crate::pictures;
use crate::profiles::Profile;
use crate::project::{refuse_game, StudioError, TIMEOUT};
use crate::sidecar::Sidecar;

fn strings(v: &Value) -> Vec<String> {
    v.as_array().map(|a| a.iter().filter_map(|x| x.as_str().map(String::from)).collect()).unwrap_or_default()
}

/// The rig as a model: {"model", "picture", "errors" (the kit's own), "scene_files"}.
pub fn open(sc: &mut Sidecar, folder: &Path) -> Result<Value, StudioError> {
    Ok(sc.call("rig.open", json!({"folder": folder}), TIMEOUT)?)
}

/// A new rig in `folder` (made there, refused inside a game), then opened.
pub fn new(sc: &mut Sidecar, profiles: &[Profile], folder: &Path, picture: &Value, size: &Value)
           -> Result<Value, StudioError> {
    refuse_game(folder, profiles)?;
    Ok(sc.call("rig.new", json!({"folder": folder, "picture": picture, "size": size}), TIMEOUT)?)
}

/// Saves what the model changed (and the picture's path when given); the kit's mistakes are given back.
pub fn save(sc: &mut Sidecar, profiles: &[Profile], folder: &Path, model: &Value, picture: &Value)
            -> Result<Vec<String>, StudioError> {
    refuse_game(folder, profiles)?;
    let r = sc.call("rig.save", json!({"folder": folder, "model": model, "picture": picture}), TIMEOUT)?;
    Ok(strings(&r["errors"]))
}

/// A new rig in `folder` from a rig folder (its files copied as they are) or a Spine skeleton (`picture` and `size`
/// needed): `{"notes"}`. Refused when the new folder is in a game, or the source is (nothing is copied out of a game).
pub fn import(sc: &mut Sidecar, profiles: &[Profile], source: &Path, folder: &Path, picture: &Value, size: &Value)
              -> Result<Value, StudioError> {
    refuse_game(folder, profiles)?;
    refuse_game(source, profiles)?;
    Ok(sc.call("rig.import", json!({"source": source, "folder": folder, "picture": picture, "size": size}), TIMEOUT)?)
}

/// The kit's files of the rig into `to` (empty or new, never in a game): the names written.
pub fn export(sc: &mut Sidecar, profiles: &[Profile], folder: &Path, to: &Path) -> Result<Vec<String>, StudioError> {
    refuse_game(folder, profiles)?;     // a rig in a game: exporting it would copy the game's files out
    refuse_game(to, profiles)?;
    let r = sc.call("rig.export", json!({"folder": folder, "to": to}), TIMEOUT)?;
    Ok(strings(&r["written"]))
}

/// A mask written into the rig folder as a PNG of one colour (`masks::png`): `alpha_b64` is the window's alpha, w x h
/// bytes, base64. Refused in a game folder, outside a rig folder, for a name that isn't `[a-z0-9_]+.png`, a size
/// other than the skin's, or alpha of the wrong length. Written aside, then moved into place.
#[allow(clippy::too_many_arguments)]
pub fn mask_write(profiles: &[Profile], folder: &Path, name: &str, w: u32, h: u32, rgb: [u8; 3], alpha_b64: &str)
                  -> Result<(), StudioError> {
    let refused = |m: String| Err(StudioError { message: m });
    refuse_game(folder, profiles)?;
    let stem = name.strip_suffix(".png").unwrap_or("");
    if stem.is_empty() || !stem.bytes().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'_') {
        return refused(format!("\"{}\" can't be a mask's name: a to z, 0 to 9 and _, ending .png", name));
    }
    // the rig's own picture (studio.json's file) is the modder's art: never written over, whatever its case
    let studio: Value = std::fs::read(folder.join("studio.json")).ok()
        .and_then(|b| serde_json::from_slice(&b).ok()).unwrap_or(Value::Null);
    if studio["picture"]["file"].as_str().is_some_and(|f| f.eq_ignore_ascii_case(name)) {
        return refused(format!("{} is the rig's picture: give the mask another name", name));
    }
    let skin: Value = match std::fs::read(folder.join("skin.json")) {
        Ok(b) if folder.join("skeleton.json").is_file() => serde_json::from_slice(&b).unwrap_or(Value::Null),
        _ => return refused(format!("{} isn't a rig folder", folder.display())),
    };
    let size = (skin["size"][0].as_f64().map(f64::round), skin["size"][1].as_f64().map(f64::round));
    if size != (Some(w as f64), Some(h as f64)) {
        return refused(format!("a mask is the rig's size ({} x {}), not {} x {}", skin["size"][0], skin["size"][1], w, h));
    }
    let alpha = match crate::masks::from_base64(alpha_b64) {
        Some(a) if a.len() == (w as usize) * (h as usize) => a,
        _ => return refused("the mask's alpha isn't w x h bytes".to_string()),
    };
    let path = folder.join(name);
    let aside = folder.join(format!(".{}.writing", name));
    std::fs::write(&aside, crate::masks::png(w, h, rgb, &alpha))
        .and_then(|_| std::fs::rename(&aside, &path))
        .map_err(|e| {
            let _ = std::fs::remove_file(&aside);
            StudioError { message: format!("{} couldn't be written: {}", path.display(), e) }
        })
}

/// A bone's painting (1.3 C) written as `paint\<bone>.png` in the rig folder, one colour (white) and the paint in its
/// alpha (`alpha_b64`: w x h bytes, base64), at a quarter of the skin's size rounded up. Refused in a game folder,
/// outside a rig folder, for a name that isn't a bone's (`[a-z][a-z0-9_]*`), another size, or alpha of the wrong
/// length. The folder is made if missing; written aside, then moved into place.
pub fn paint_write(profiles: &[Profile], folder: &Path, bone: &str, w: u32, h: u32, alpha_b64: &str)
                   -> Result<(), StudioError> {
    let refused = |m: String| Err(StudioError { message: m });
    refuse_game(folder, profiles)?;
    paint_name(bone)?;
    let skin: Value = match std::fs::read(folder.join("skin.json")) {
        Ok(b) if folder.join("skeleton.json").is_file() => serde_json::from_slice(&b).unwrap_or(Value::Null),
        _ => return refused(format!("{} isn't a rig folder", folder.display())),
    };
    let quarter = |v: &Value| v.as_f64().map(|x| (x.round() / 4.0).ceil());
    if (quarter(&skin["size"][0]), quarter(&skin["size"][1])) != (Some(w as f64), Some(h as f64)) {
        return refused(format!("a painting is a quarter of the rig's size ({} x {}), not {} x {}",
                               skin["size"][0], skin["size"][1], w, h));
    }
    let alpha = match crate::masks::from_base64(alpha_b64) {
        Some(a) if a.len() == (w as usize) * (h as usize) => a,
        _ => return refused("the painting's alpha isn't w x h bytes".to_string()),
    };
    let dir = folder.join("paint");
    let path = dir.join(format!("{}.png", bone));
    let aside = dir.join(format!(".{}.png.writing", bone));
    std::fs::create_dir_all(&dir)
        .and_then(|_| std::fs::write(&aside, crate::masks::png(w, h, [255, 255, 255], &alpha)))
        .and_then(|_| std::fs::rename(&aside, &path))
        .map_err(|e| {
            let _ = std::fs::remove_file(&aside);
            StudioError { message: format!("{} couldn't be written: {}", path.display(), e) }
        })
}

/// A bone's painting removed (its bone renamed or gone, or all of it erased); none there is fine.
pub fn paint_remove(profiles: &[Profile], folder: &Path, bone: &str) -> Result<(), StudioError> {
    refuse_game(folder, profiles)?;
    paint_name(bone)?;
    let path = folder.join("paint").join(format!("{}.png", bone));
    match std::fs::remove_file(&path) {
        Err(e) if e.kind() != std::io::ErrorKind::NotFound =>
            Err(StudioError { message: format!("{} couldn't be removed: {}", path.display(), e) }),
        _ => Ok(()),
    }
}

/// The rig's maps.json (1.3 D): the window's text, each painted bone's painting at the grids' points. Refused in a
/// game folder, outside a rig folder, and for text that isn't JSON with `"format": 1` and the skin's `"size"`.
/// Written aside, then moved into place.
pub fn maps_write(profiles: &[Profile], folder: &Path, text: &str) -> Result<(), StudioError> {
    sized_json_write(profiles, folder, "maps.json", text)
}

/// The rig's mesh.json (the mesh step): the window's text, a mesh a quality tier following the paintings. Refused as
/// maps.json is (a game folder, outside a rig folder, not JSON with `"format": 1` and the skin's `"size"`).
pub fn mesh_write(profiles: &[Profile], folder: &Path, text: &str) -> Result<(), StudioError> {
    sized_json_write(profiles, folder, "mesh.json", text)
}

/// The rig's mesh.json removed (no painted bone left); none there is fine.
pub fn mesh_remove(profiles: &[Profile], folder: &Path) -> Result<(), StudioError> {
    file_remove(profiles, folder, "mesh.json")
}

// a file of the window's beside the skin (maps.json, mesh.json): JSON, format 1, the skin's size; written aside, then
// moved into place
fn sized_json_write(profiles: &[Profile], folder: &Path, name: &str, text: &str) -> Result<(), StudioError> {
    let refused = |m: String| Err(StudioError { message: m });
    refuse_game(folder, profiles)?;
    let skin: Value = match std::fs::read(folder.join("skin.json")) {
        Ok(b) if folder.join("skeleton.json").is_file() => serde_json::from_slice(&b).unwrap_or(Value::Null),
        _ => return refused(format!("{} isn't a rig folder", folder.display())),
    };
    let maps: Value = match serde_json::from_str(text) {
        Ok(v) => v,
        Err(_) => return refused(format!("{} isn't JSON", name)),
    };
    if maps["format"].as_i64() != Some(1) {
        return refused(format!("{} isn't {{\"format\": 1, ...}}", name));
    }
    let size = |v: &Value| (v[0].as_f64().map(f64::round), v[1].as_f64().map(f64::round));
    if size(&maps["size"]) != size(&skin["size"]) || size(&skin["size"]).0.is_none() {
        return refused(format!("{}'s size isn't the rig's ({} x {})", name, skin["size"][0], skin["size"][1]));
    }
    let path = folder.join(name);
    let aside = folder.join(format!(".{}.writing", name));
    std::fs::write(&aside, text.as_bytes())
        .and_then(|_| std::fs::rename(&aside, &path))
        .map_err(|e| {
            let _ = std::fs::remove_file(&aside);
            StudioError { message: format!("{} couldn't be written: {}", path.display(), e) }
        })
}

/// The rig's maps.json removed (no painted bone left); none there is fine.
pub fn maps_remove(profiles: &[Profile], folder: &Path) -> Result<(), StudioError> {
    file_remove(profiles, folder, "maps.json")
}

fn file_remove(profiles: &[Profile], folder: &Path, name: &str) -> Result<(), StudioError> {
    refuse_game(folder, profiles)?;
    let path = folder.join(name);
    match std::fs::remove_file(&path) {
        Err(e) if e.kind() != std::io::ErrorKind::NotFound =>
            Err(StudioError { message: format!("{} couldn't be removed: {}", path.display(), e) }),
        _ => Ok(()),
    }
}

// ---- fills (rigs stage 2): fill\<bone>.png behind a cut part, and Export the hole's two working files -----------------
fn rig_folder(folder: &Path) -> Result<(), StudioError> {
    if folder.join("skin.json").is_file() && folder.join("skeleton.json").is_file() {
        Ok(())
    } else {
        Err(StudioError { message: format!("{} isn't a rig folder", folder.display()) })
    }
}

// a fill's file name: a bone's name (or its _hole / _start working file), ending .png; (1.4.5) in a picture's folder,
// `<picture>/<name>`, the picture's name as the Studio writes it (a to z first, then a to z, 0 to 9 and _). (Part 2)
// A piece's art, `art/<picture>/<piece>.png`, and its shape, `piece/<piece>.png`, go in their own folders beside the
// skin; a picture's folder under fill\ is never named art or piece. The folder it goes in, and the name there.
fn fill_name(name: &str) -> Result<(&'static str, &str), StudioError> {
    let bad = || Err(StudioError {
        message: format!("\"{}\" isn't a fill's name: a bone's name ending .png, in a picture's folder or not (or a \
                          piece's art, art/<picture>/<piece>.png, or shape, piece/<piece>.png)", name),
    });
    let png = |f: &str| f.strip_suffix(".png").is_some_and(|stem| paint_name(stem).is_ok());
    let parts: Vec<&str> = name.split('/').collect();
    match parts.as_slice() {
        ["art", pic, file] if paint_name(pic).is_ok() && png(file) => Ok(("art", &name[4..])),
        ["piece", file] if png(file) => Ok(("piece", &name[6..])),
        [pic, file] if *pic != "art" && *pic != "piece" && paint_name(pic).is_ok() && png(file) => Ok(("fill", name)),
        [file] if png(file) => Ok(("fill", name)),
        _ => bad(),
    }
}

/// A fill picture written as `fill\<name>` in the rig folder (`name`: `<bone>.png`, `<bone>_hole.png` or
/// `<bone>_start.png`; 1.4.5 part 2: `art/<picture>/<piece>.png` and `piece/<piece>.png` beside the skin), from the
/// window's pixels (`rgba_b64`: w x h x 4 bytes, base64). Refused in a game folder,
/// outside a rig folder, for another name, an empty picture, or pixels of the wrong length. Written aside, then moved.
pub fn fill_write(profiles: &[Profile], folder: &Path, name: &str, w: u32, h: u32, rgba_b64: &str)
                  -> Result<(), StudioError> {
    let refused = |m: String| Err(StudioError { message: m });
    refuse_game(folder, profiles)?;
    let (into, name) = fill_name(name)?;
    rig_folder(folder)?;
    if w == 0 || h == 0 {
        return refused("a fill picture is at least 1 x 1".to_string());
    }
    let rgba = match crate::masks::from_base64(rgba_b64) {
        Some(a) if a.len() == (w as usize) * (h as usize) * 4 => a,
        _ => return refused("the fill's pixels aren't w x h x 4 bytes".to_string()),
    };
    put(&folder.join(into), name, &crate::masks::png_rgba(w, h, &rgba))
}

fn put(dir: &Path, name: &str, bytes: &[u8]) -> Result<(), StudioError> {
    // name may be <picture>/<file> (1.4.5): written in that folder, aside beside it
    let path = name.split('/').fold(dir.to_path_buf(), |p, s| p.join(s));
    let dir = path.parent().unwrap_or(dir).to_path_buf();
    let file = name.rsplit('/').next().unwrap_or(name);
    let aside = dir.join(format!(".{}.writing", file));
    std::fs::create_dir_all(&dir)
        .and_then(|_| std::fs::write(&aside, bytes))
        .and_then(|_| std::fs::rename(&aside, &path))
        .map_err(|e| {
            let _ = std::fs::remove_file(&aside);
            StudioError { message: format!("{} couldn't be written: {}", path.display(), e) }
        })
}

/// A picture of the person's own (`from`, a PNG painted over `<bone>_start.png`) copied to `fill\<name>` when it is
/// the hole's box's size (`bx`: x0, y0, x1, y1); refused otherwise, in a game folder, or outside a rig folder.
pub fn fill_use(profiles: &[Profile], folder: &Path, bone: &str, name: &str, from: &Path, bx: [u32; 4])
                -> Result<(), StudioError> {
    refuse_game(folder, profiles)?;
    paint_name(bone)?;
    let (into, name) = fill_name(name)?;
    rig_folder(folder)?;
    let bytes = std::fs::read(from)
        .map_err(|e| StudioError { message: format!("{} couldn't be read: {}", from.display(), e) })?;
    let (w, h) = crate::masks::png_size(&bytes).ok_or_else(|| StudioError {
        message: format!("{} isn't a PNG picture: save it as PNG (with its transparency)", from.display()),
    })?;
    let (bw, bh) = (bx[2].saturating_sub(bx[0]), bx[3].saturating_sub(bx[1]));
    if (w, h) != (bw, bh) {
        return Err(StudioError {
            message: format!("That picture is {} x {}; the hole's box is {} x {}: paint over {}_start.png and save it at \
                              the same size.", w, h, bw, bh, bone),
        });
    }
    put(&folder.join(into), name, &bytes)
}

// a bone's name, as the Studio allows them: a to z first, then a to z, 0 to 9 and _
fn paint_name(bone: &str) -> Result<(), StudioError> {
    let b = bone.as_bytes();
    if b.first().is_some_and(|c| c.is_ascii_lowercase())
        && b.iter().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || *c == b'_') {
        Ok(())
    } else {
        Err(StudioError { message: format!("\"{}\" isn't a bone's name: a painting is named for its bone", bone) })
    }
}

/// The kit's mistakes for the model, nothing written.
pub fn check(sc: &mut Sidecar, folder: &Path, model: &Value) -> Result<Vec<String>, StudioError> {
    let r = sc.call("rig.check", json!({"folder": folder, "model": model}), TIMEOUT)?;
    Ok(strings(&r["errors"]))
}

/// What the kit would play after a save, written nowhere: the files saving would write, the kit's words if it
/// refuses them, the animation, the deepest moment, each quality tier's knobs and drawn bones, and the kit's skin
/// shader (scmk_rig_project.preview_rig).
pub fn preview(sc: &mut Sidecar, folder: &Path, model: &Value) -> Result<Value, StudioError> {
    Ok(sc.call("rig.preview", json!({"folder": folder, "model": model}), TIMEOUT)?)
}

/// The rig's picture, its bytes: {"game": name} from the chosen game, {"file": name} from the rig folder.
pub fn picture(profile: Option<&Profile>, folder: &Path, picture: &Value) -> Result<Vec<u8>, StudioError> {
    if let Some(name) = picture.get("game").and_then(Value::as_str) {
        let game = profile.ok_or_else(|| StudioError {
            message: format!("choose the game in the toolbar: the rig's picture is the game's {}", name),
        })?;
        return pictures::read(game, name);
    }
    if let Some(name) = picture.get("file").and_then(Value::as_str) {
        return pictures::file_under(folder, name);
    }
    Err(StudioError { message: "the rig has no picture yet: choose one".into() })
}
