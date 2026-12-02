//! The commands the interface calls. Each gives its result or a StudioError ({"message": ...}), which the interface
//! shows in its message bar.
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use serde::Serialize;
use serde_json::{json, Value};
use studio_core::profiles::{self, Profile};
use studio_core::project::{self, Project, StudioError, TIMEOUT};
use studio_core::sidecar::{Sidecar, SidecarCmd};

pub const VERSION: &str = "0.1.0";

pub struct Studio {
    pub sidecar: Mutex<Sidecar>,
    pub profiles: Mutex<Vec<Profile>>,
    pub project: Mutex<Option<Project>>,
    pub config: PathBuf,
}

/// The repo the app was built in, when it is still there (a development build runs the sidecar's script there).
pub fn repo_dir() -> Option<PathBuf> {
    let repo = Path::new(env!("CARGO_MANIFEST_DIR")).join("..").join("..").join("..");
    repo.join("SCModKit").join("scmk_00_core.rpy").is_file().then_some(repo)
}

pub fn sidecar_cmd() -> SidecarCmd {
    let app_dir = std::env::current_exe().ok().and_then(|p| p.parent().map(Path::to_path_buf)).unwrap_or_default();
    SidecarCmd::find(&app_dir, repo_dir().as_deref())
        .unwrap_or_else(|| SidecarCmd::program(app_dir.join("scmk-sidecar.exe")))
}

impl Studio {
    pub fn new(config: PathBuf) -> Self {
        Studio {
            sidecar: Mutex::new(Sidecar::new(sidecar_cmd())),
            profiles: Mutex::new(profiles::load(&config)),
            project: Mutex::new(None),
            config,
        }
    }
}

fn err(message: impl Into<String>) -> StudioError {
    StudioError { message: message.into() }
}

#[derive(Serialize)]
pub struct StudioInfo {
    version: &'static str,
    kit: Option<String>,
    sidecar_error: Option<String>,
}

#[tauri::command(async)]
pub fn studio_info(studio: tauri::State<Studio>) -> StudioInfo {
    match studio.sidecar.lock().unwrap().call("ping", json!({}), TIMEOUT) {
        Ok(r) => StudioInfo { version: VERSION, kit: r["kit"].as_str().map(String::from), sidecar_error: None },
        Err(e) => StudioInfo { version: VERSION, kit: None, sidecar_error: Some(e.to_string()) },
    }
}

#[tauri::command(async)]
pub fn templates(studio: tauri::State<Studio>) -> Result<Value, StudioError> {
    Ok(studio.sidecar.lock().unwrap().call("templates", json!({}), TIMEOUT)?)
}

#[tauri::command(async)]
pub fn profiles_list(studio: tauri::State<Studio>) -> Vec<Profile> {
    studio.profiles.lock().unwrap().clone()
}

#[tauri::command(async)]
pub fn profile_add(studio: tauri::State<Studio>, folder: PathBuf) -> Result<Profile, StudioError> {
    let p = profiles::detect(&folder)
        .ok_or_else(|| err(format!("{} is not a Ren'Py game folder (it needs game\\, renpy\\ and the game's .exe)", folder.display())))?;
    let mut all = studio.profiles.lock().unwrap();
    all.retain(|g| g.folder != p.folder);
    all.push(p.clone());
    profiles::save(&studio.config, &all).map_err(|e| err(format!("the game list couldn't be saved: {}", e)))?;
    Ok(p)
}

#[tauri::command(async)]
pub fn mod_new(studio: tauri::State<Studio>, template: String, mod_id: String, name: String, author: String,
               out: PathBuf) -> Result<Project, StudioError> {
    let games = studio.profiles.lock().unwrap().clone();
    let p = project::new_mod(&mut studio.sidecar.lock().unwrap(), &games, &template, &mod_id, &name, &author, &out)?;
    *studio.project.lock().unwrap() = Some(p.clone());
    Ok(p)
}

#[tauri::command(async)]
pub fn mod_open(studio: tauri::State<Studio>, folder: PathBuf) -> Result<Project, StudioError> {
    let p = project::open(&mut studio.sidecar.lock().unwrap(), &folder)?;
    *studio.project.lock().unwrap() = Some(p.clone());
    Ok(p)
}

#[tauri::command(async)]
pub fn mod_save(studio: tauri::State<Studio>, info: Value, data: Value) -> Result<Project, StudioError> {
    let games = studio.profiles.lock().unwrap().clone();
    let mut slot = studio.project.lock().unwrap();
    let p = slot.as_mut().ok_or_else(|| err("no mod is open"))?;
    p.info = info;
    p.data = data;
    p.dirty = true;
    project::save(&mut studio.sidecar.lock().unwrap(), &games, p)?;
    Ok(p.clone())
}

#[tauri::command(async)]
pub fn mod_check(studio: tauri::State<Studio>, info: Value, data: Value) -> Result<Project, StudioError> {
    let mut slot = studio.project.lock().unwrap();
    let p = slot.as_mut().ok_or_else(|| err("no mod is open"))?;
    p.info = info;
    p.data = data;
    project::check(&mut studio.sidecar.lock().unwrap(), p)?;
    Ok(p.clone())
}

#[tauri::command(async)]
pub fn project_state(studio: tauri::State<Studio>) -> Option<Project> {
    studio.project.lock().unwrap().clone()
}
