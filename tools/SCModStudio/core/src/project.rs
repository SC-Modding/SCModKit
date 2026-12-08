//! The mod being worked on: made, opened and saved through the sidecar (the Mod Maker's core), never inside a game
//! folder.
use std::fmt;
use std::path::{Path, PathBuf};
use std::time::Duration;

use serde::Serialize;
use serde_json::{json, Value};

use crate::live::{self, Link};
use crate::profiles::{inside_game, Profile};
use crate::sidecar::{Sidecar, SidecarError};

/// How long a step of the sidecar may take.
pub const TIMEOUT: Duration = Duration::from_secs(10);
/// How long a long job (a download, a translation, a copy into the game) may stay quiet.
pub const LONG_IDLE: Duration = Duration::from_secs(120);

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

/// A long job (a translation, a download, a conversion) running: other steps are refused until it ends, so a Save
/// or an edit sent from the window can't bring back the mod as it was before the job changed it.
#[derive(Default)]
pub struct Busy(std::sync::Mutex<Option<&'static str>>);

/// Ends the job when dropped.
pub struct BusyJob<'a>(&'a Busy);

impl Busy {
    pub fn start(&self, what: &'static str) -> Result<BusyJob<'_>, StudioError> {
        let mut now = self.0.lock().unwrap();
        if let Some(running) = *now {
            return Err(StudioError { message: format!("{} is running: wait until it ends", running) });
        }
        *now = Some(what);
        Ok(BusyJob(self))
    }

    pub fn check(&self) -> Result<(), StudioError> {
        match *self.0.lock().unwrap() {
            Some(running) => Err(StudioError { message: format!("{} is running: wait until it ends", running) }),
            None => Ok(()),
        }
    }
}

impl Drop for BusyJob<'_> {
    fn drop(&mut self) {
        *self.0 .0.lock().unwrap() = None;
    }
}

/// Refused when the path is in a game folder: the Studio never writes there.
pub fn refuse_game(path: &Path, profiles: &[Profile]) -> Result<(), StudioError> {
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

/// Saves, mistakes or not, as the Mod Maker does (the game keeps a mod with mistakes off); gives the mistakes back.
pub fn save(sc: &mut Sidecar, profiles: &[Profile], p: &mut Project) -> Result<Vec<String>, StudioError> {
    refuse_game(&p.folder, profiles)?;
    let r = sc.call("mod.save", json!({"folder": p.folder, "info": p.info, "data": p.data}), TIMEOUT)?;
    p.dirty = false;
    p.errors = strings(&r["errors"]);
    Ok(p.errors.clone())
}

/// The first mistake of the mod as saved in `folder` (the live link's check before scmk.json or mod.json go to the
/// game): None when it has none; a file that can't be read at all (broken JSON) is a mistake too.
pub fn first_mistake(sc: &mut Sidecar, folder: &Path) -> Option<String> {
    match open(sc, folder) {
        Ok(p) => p.errors.into_iter().next(),
        Err(e) => Some(e.message),
    }
}

/// Checks the mod as it is being edited, without saving it (its mistakes, also kept in the project).
pub fn check(sc: &mut Sidecar, p: &mut Project) -> Result<Vec<String>, StudioError> {
    let r = sc.call("mod.check", json!({"folder": p.folder, "info": p.info, "data": p.data}), TIMEOUT)?;
    p.errors = strings(&r["errors"]);
    Ok(p.errors.clone())
}

/// A step on the mod being edited (a form, a list, the scmk.json text): the sidecar gets the mod as it is and
/// gives back the data (and its mistakes when it checks); the project keeps them. `edits`: it may change the mod.
pub fn edit(sc: &mut Sidecar, p: &mut Project, method: &str, mut params: Value, edits: bool) -> Result<Value, StudioError> {
    params["folder"] = json!(p.folder);
    params["info"] = p.info.clone();
    params["data"] = p.data.clone();
    let r = sc.call(method, params, TIMEOUT)?;
    if let Some(d) = r.get("data") {
        p.data = d.clone();
    }
    if r.get("errors").is_some() {
        p.errors = strings(&r["errors"]);
    }
    if edits && r.get("changed") != Some(&json!(false)) && r.get("moved") != Some(&json!(false)) {
        p.dirty = true;
    }
    Ok(r)
}

/// Try it in the game: saves, refuses a mod with mistakes (the game would keep it off), copies it into the game's
/// mods folder and switches it on (the Mod Maker's install: the only thing the Studio puts in a game folder, and
/// never the game's own files), then starts the game with `start(exe, folder)`. What happened, in words.
///
/// With a `link` (1.1, the live link): a game already running on that link gets nothing new from Try it (the link
/// sends what was just saved): "applied to the running game", no second game. Otherwise `link.json` is written before
/// the game starts, so the kit in it listens.
pub fn try_in_game(sc: &mut Sidecar, profiles: &[Profile], p: &mut Project, profile_id: &str, link: Option<&Link>,
                   start: &mut dyn FnMut(&Path, &Path) -> std::io::Result<()>) -> Result<Vec<String>, StudioError> {
    let game = profiles
        .iter()
        .find(|g| g.id == profile_id)
        .ok_or_else(|| StudioError { message: format!("no game {}: add the game first", profile_id) })?
        .clone();
    let errors = save(sc, profiles, p)?;
    if !errors.is_empty() {
        return Err(StudioError {
            message: format!("Saved, but it has mistakes: the game would keep it off. Fix them first:\n{}", errors.join("\n")),
        });
    }
    if let Some(link) = link {
        let now = live::now();
        let state = live::read_state(&game.folder).filter(|s| s.token == link.token);
        if state.as_ref().is_some_and(|s| live::alive(s, now)) {
            return Ok(vec!["applied to the running game".into()]);
        }
        // the game of this link is still starting (its link.json written lately, no heartbeat ever): no second one
        let starting = state.is_none()
            && live::read_link(&game.folder)
                .is_some_and(|l| l.token == link.token && now - (l.written as f64) < live::FIRST);
        if starting {
            return Ok(vec!["the game is starting: it gets what you saved".into()]);
        }
    }
    let r = sc.call("mod.install", json!({"folder": p.folder, "game": game.folder}), LONG_IDLE)?;
    if let Some(link) = link {
        live::write_link(&game.folder, link)
            .map_err(|e| StudioError { message: format!("the game couldn't be linked: {}", e) })?;
    }
    start(&game.exe, &game.folder).map_err(|e| StudioError { message: format!("the game couldn't start: {}", e) })?;
    Ok(strings(&r["said"]))
}

/// A converted copy Try it may put in a game: a folder with its mod.json, outside every game folder.
pub fn check_copy(copy: &Path, profiles: &[Profile]) -> Result<(), StudioError> {
    if !copy.join("mod.json").is_file() {
        return Err(StudioError { message: format!("There's no converted copy at {}: make the copy first.", copy.display()) });
    }
    if inside_game(copy, profiles) {
        return Err(StudioError {
            message: format!("{} is inside a game folder: the copy is made elsewhere, and Try it puts it in the game.", copy.display()),
        });
    }
    Ok(())
}

/// Try it on a converted copy: the copy into the game's mods folder (the original mod switched off there, never
/// deleted), then the game started with `start(exe, folder)`. What happened, in words, and the folders switched off.
pub fn try_copy_in_game(sc: &mut Sidecar, profiles: &[Profile], copy: &Path, original: &Path, profile_id: &str,
                        start: &mut dyn FnMut(&Path, &Path) -> std::io::Result<()>) -> Result<Value, StudioError> {
    check_copy(copy, profiles)?;
    let game = profiles
        .iter()
        .find(|g| g.id == profile_id)
        .ok_or_else(|| StudioError { message: format!("no game {}: add the game first", profile_id) })?
        .clone();
    let r = sc.call("convert.install", json!({"folder": copy, "original": original, "game": game.folder}), LONG_IDLE)?;
    start(&game.exe, &game.folder).map_err(|e| StudioError { message: format!("the game couldn't start: {}", e) })?;
    Ok(json!({"said": strings(&r["said"]), "off": strings(&r["off"])}))
}

/// A page of the kit's own docs by its path in the download ("docs/code/CONVERT.md"): the file, only when it is a
/// .md under `docs` (the folder given), found there.
pub fn resolve_doc(docs: &Path, rel: &str) -> Result<PathBuf, StudioError> {
    let bad = || StudioError { message: format!("{} isn't a page of the kit's docs", rel) };
    let rest = rel.replace('\\', "/");
    let rest = rest.strip_prefix("docs/").ok_or_else(bad)?;
    if !rest.ends_with(".md") || rest.split('/').any(|p| p.is_empty() || p == "." || p == ".." || p.contains(':')) {
        return Err(bad());
    }
    let base = docs.canonicalize().map_err(|_| StudioError { message: "the kit's docs folder isn't there".into() })?;
    let file = base.join(rest).canonicalize().map_err(|_| bad())?;
    if !file.starts_with(&base) || !file.is_file() {
        return Err(bad());
    }
    Ok(file)
}
