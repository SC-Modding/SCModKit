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
