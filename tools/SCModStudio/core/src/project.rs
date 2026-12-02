//! The mod being worked on: made, opened and saved through the sidecar (the Mod Maker's core), never inside a game
//! folder.
use std::fmt;
use std::path::{Path, PathBuf};
use std::time::Duration;

use serde::Serialize;
use serde_json::{json, Value};

use crate::profiles::{inside_game, Profile};
use crate::sidecar::{Sidecar, SidecarError};

/// How long a step of the sidecar may take.
pub const TIMEOUT: Duration = Duration::from_secs(10);

#[derive(Debug, Clone, Serialize)]
pub struct Project {
    pub folder: PathBuf,
    pub id: String,
    pub info: Value,
    pub data: Value,
    pub errors: Vec<String>,
    pub dirty: bool,
}

/// What the interface shows: one message.
#[derive(Debug, Clone, Serialize)]
pub struct StudioError {
    pub message: String,
}

impl fmt::Display for StudioError {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "{}", self.message)
    }
}

impl From<SidecarError> for StudioError {
    fn from(e: SidecarError) -> Self {
        StudioError { message: e.to_string() }
    }
}

fn refuse_game(path: &Path, profiles: &[Profile]) -> Result<(), StudioError> {
    if inside_game(path, profiles) {
        return Err(StudioError {
            message: format!("{} is inside a game folder: the Studio never writes there (make the mod elsewhere, then try it in the game)", path.display()),
        });
    }
    Ok(())
}

fn strings(v: &Value) -> Vec<String> {
    v.as_array().map(|a| a.iter().filter_map(|x| x.as_str().map(String::from)).collect()).unwrap_or_default()
}

pub fn open(sc: &mut Sidecar, folder: &Path) -> Result<Project, StudioError> {
    let r = sc.call("mod.open", json!({"folder": folder}), TIMEOUT)?;
    Ok(Project {
        folder: PathBuf::from(r["folder"].as_str().unwrap_or_default()),
        id: r["id"].as_str().unwrap_or_default().into(),
        info: r["info"].clone(),
        data: r["data"].clone(),
        errors: strings(&r["errors"]),
        dirty: false,
    })
}

pub fn new_mod(sc: &mut Sidecar, profiles: &[Profile], template: &str, mod_id: &str, name: &str, author: &str,
               out: &Path) -> Result<Project, StudioError> {
    refuse_game(out, profiles)?;
    let r = sc.call("mod.new", json!({"template": template, "mod_id": mod_id, "name": name, "author": author, "out": out}), TIMEOUT)?;
    open(sc, Path::new(r["folder"].as_str().unwrap_or_default()))
}

/// Saves when the mod has no mistakes (they are given back otherwise, and nothing is written).
pub fn save(sc: &mut Sidecar, profiles: &[Profile], p: &mut Project) -> Result<Vec<String>, StudioError> {
    refuse_game(&p.folder, profiles)?;
    let r = sc.call("mod.save", json!({"folder": p.folder, "info": p.info, "data": p.data}), TIMEOUT)?;
    let errors = strings(&r["errors"]);
    if errors.is_empty() {
        p.dirty = false;
    }
    p.errors = errors.clone();
    Ok(errors)
}

/// Checks the mod as it is being edited, without saving it (its mistakes, also kept in the project).
pub fn check(sc: &mut Sidecar, p: &mut Project) -> Result<Vec<String>, StudioError> {
    let r = sc.call("mod.check", json!({"folder": p.folder, "info": p.info, "data": p.data}), TIMEOUT)?;
    p.errors = strings(&r["errors"]);
    Ok(p.errors.clone())
}
