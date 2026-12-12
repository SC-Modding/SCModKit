//! The commands the interface calls. Each gives its result or a StudioError ({"message": ...}), which the interface
//! shows in its message bar. Long jobs (model downloads, translation) send their progress as "studio://progress"
//! events while they run.
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use std::time::Duration;

use serde::Serialize;
use serde_json::{json, Value};
use studio_core::live::{self, Link, Watch};
use studio_core::pictures;
use studio_core::rig;
use studio_core::profiles::{self, Profile};
use studio_core::project::{self, refuse_game, Busy, Project, StudioError, LONG_IDLE, TIMEOUT};
use studio_core::sidecar::{Sidecar, SidecarCmd};
use tauri::{Emitter, Manager};

pub const VERSION: &str = env!("CARGO_PKG_VERSION");    // Cargo.toml's: one place to bump

pub struct Studio {
    pub sidecar: Mutex<Sidecar>,
    /// (stage 2) a second sidecar for the AI fill, a job that waits on ComfyUI: the first stays free meanwhile
    pub jobs: Mutex<Sidecar>,
    /// the file whose appearing stops the AI fill running in `jobs`
    pub ai_stop: PathBuf,
    pub profiles: Mutex<Vec<Profile>>,
    pub project: Mutex<Option<Project>>,
    pub config: PathBuf,
    /// a long job running: steps that change the mod wait for it to end (they are refused meanwhile)
    pub busy: Busy,
    /// the live link (1.1): the game Try it started and the mod linked to it, while the watch runs
    pub live: Mutex<Option<LiveLink>>,
    /// +1 for each watch started or link ended: an older watch sees it and stops
    pub live_gen: AtomicU64,
}

/// The game Try it started and the mod linked to it.
#[derive(Clone)]
pub struct LiveLink {
    pub game: PathBuf,
    pub mod_dir: PathBuf,
    pub link: Link,
}

/// The repo the app was built in, when it is still there (a development build runs the sidecar's script there).
#[cfg(debug_assertions)]
pub fn repo_dir() -> Option<PathBuf> {
    let repo = Path::new(env!("CARGO_MANIFEST_DIR")).join("..").join("..").join("..");
    repo.join("SCModKit").join("scmk_00_core.rpy").is_file().then_some(repo)
}

/// A release build keeps no build folder (env!("CARGO_MANIFEST_DIR") would be a string in the exe): the sidecar and
/// the docs are next to the package.
#[cfg(not(debug_assertions))]
pub fn repo_dir() -> Option<PathBuf> {
    None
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
            jobs: Mutex::new(Sidecar::new(sidecar_cmd())),
            ai_stop: std::env::temp_dir().join(format!("scmk_studio_ai_stop_{}", std::process::id())),
            profiles: Mutex::new(profiles::load(&config)),
            project: Mutex::new(None),
            config,
            busy: Busy::default(),
            live: Mutex::new(None),
            live_gen: AtomicU64::new(0),
        }
    }

    /// The link for Try it of `mod_dir` in `game`: the running one's token again (the same game goes on), or a new.
    fn link_for(&self, game: &Path, mod_dir: &Path) -> Link {
        let folder = mod_dir.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default();
        let current = self.live.lock().unwrap().as_ref()
            .filter(|l| l.game == game && l.mod_dir == mod_dir)
            .map(|l| l.link.clone());
        live::link_for(game, &folder, current.as_ref(), live::now())
    }

    /// The watch on a link, every 250 ms in its own thread, its events to the window as "studio://live"; one that
    /// already watches this link goes on.
    fn start_watch(&self, app: &tauri::AppHandle, game: PathBuf, mod_dir: PathBuf, link: Link) {
        {
            let mut slot = self.live.lock().unwrap();
            if slot.as_ref().is_some_and(|l| l.game == game && l.mod_dir == mod_dir && l.link.token == link.token) {
                return;
            }
            *slot = Some(LiveLink { game: game.clone(), mod_dir: mod_dir.clone(), link: link.clone() });
        }
        let generation = self.live_gen.fetch_add(1, Ordering::SeqCst) + 1;
        let app = app.clone();
        std::thread::spawn(move || {
            let mut watch = Watch::new(&game, &mod_dir, link, live::now());
            loop {
                let studio = app.state::<Studio>();
                if studio.live_gen.load(Ordering::SeqCst) != generation {
                    return;
                }
                let (events, go) = watch.step(live::now(), &mut || {
                    // the mod as saved: its first mistake, broken JSON too (scmk.json or mod.json then wait)
                    let mut sc = studio.sidecar.lock().unwrap();
                    project::first_mistake(&mut sc, &mod_dir)
                });
                for e in events {
                    let _ = app.emit("studio://live", e);
                }
                if !go {
                    if studio.live_gen.load(Ordering::SeqCst) == generation {
                        *studio.live.lock().unwrap() = None;
                    }
                    return;
                }
                std::thread::sleep(Duration::from_millis(250));
            }
        });
    }

    /// The link ends (another mod opened, the Studio closing): the watch stops, the kit stops listening.
    pub fn end_live(&self) {
        self.live_gen.fetch_add(1, Ordering::SeqCst);
        if let Some(l) = self.live.lock().unwrap().take() {
            live::remove_link(&l.game);
        }
    }

    /// Another mod than the linked one is opened: the link ends.
    fn end_live_unless(&self, mod_dir: &Path) {
        let other = self.live.lock().unwrap().as_ref().is_some_and(|l| l.mod_dir != mod_dir);
        if other {
            self.end_live();
        }
    }

    fn game(&self, id: &str) -> Result<Profile, StudioError> {
        self.profiles.lock().unwrap().iter().find(|g| g.id == id).cloned()
            .ok_or_else(|| err(format!("no game {}: add the game first", id)))
    }

    /// A step on the open mod, as the interface has it (info, data): the project takes them first.
    fn on_mod<T>(&self, info: Value, data: Value,
                 f: impl FnOnce(&mut Sidecar, &mut Project) -> Result<T, StudioError>) -> Result<T, StudioError> {
        self.busy.check()?;
        let mut slot = self.project.lock().unwrap();
        let p = slot.as_mut().ok_or_else(|| err("no mod is open"))?;
        p.info = info;
        p.data = data;
        f(&mut self.sidecar.lock().unwrap(), p)
    }
}

fn err(message: impl Into<String>) -> StudioError {
    StudioError { message: message.into() }
}

fn progress(app: &tauri::AppHandle) -> impl FnMut(Value) + '_ {
    move |p| {
        let _ = app.emit("studio://progress", p);
    }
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
    studio.busy.check()?;
    let games = studio.profiles.lock().unwrap().clone();
    let p = project::new_mod(&mut studio.sidecar.lock().unwrap(), &games, &template, &mod_id, &name, &author, &out)?;
    studio.end_live_unless(&p.folder);
    *studio.project.lock().unwrap() = Some(p.clone());
    Ok(p)
}

#[tauri::command(async)]
pub fn mod_open(studio: tauri::State<Studio>, folder: PathBuf) -> Result<Project, StudioError> {
    studio.busy.check()?;
    let p = project::open(&mut studio.sidecar.lock().unwrap(), &folder)?;
    studio.end_live_unless(&p.folder);
    *studio.project.lock().unwrap() = Some(p.clone());
    Ok(p)
}

#[tauri::command(async)]
pub fn mod_save(studio: tauri::State<Studio>, info: Value, data: Value) -> Result<Project, StudioError> {
    let games = studio.profiles.lock().unwrap().clone();
    studio.on_mod(info, data, |sc, p| {
        p.dirty = true;
        project::save(sc, &games, p)?;
        Ok(p.clone())
    })
}

#[tauri::command(async)]
pub fn mod_check(studio: tauri::State<Studio>, info: Value, data: Value) -> Result<Project, StudioError> {
    studio.on_mod(info, data, |sc, p| {
        project::check(sc, p)?;
        Ok(p.clone())
    })
}

#[tauri::command(async)]
pub fn project_state(studio: tauri::State<Studio>) -> Option<Project> {
    studio.project.lock().unwrap().clone()
}

// ---- the lists and the forms (the Mod Maker's, through the sidecar) -------------------------------------------
#[tauri::command(async)]
pub fn mod_rows(studio: tauri::State<Studio>, info: Value, data: Value, lang: String) -> Result<Value, StudioError> {
    studio.on_mod(info, data, |sc, p| project::edit(sc, p, "mod.rows", json!({"lang": lang}), false))
}

#[tauri::command(async)]
pub fn form_spec(studio: tauri::State<Studio>, info: Value, data: Value, kind: String, at: Value, lang: String,
                 index: Value) -> Result<Value, StudioError> {
    studio.on_mod(info, data, |sc, p| {
        project::edit(sc, p, "form.spec", json!({"kind": kind, "at": at, "lang": lang, "index": index}), false)
    })
}

#[tauri::command(async)]
#[allow(clippy::too_many_arguments)]
pub fn form_apply(studio: tauri::State<Studio>, info: Value, data: Value, kind: String, at: Value, lang: String,
                  index: Value, values: Value) -> Result<Value, StudioError> {
    studio.on_mod(info, data, |sc, p| {
        project::edit(sc, p, "form.apply", json!({"kind": kind, "at": at, "lang": lang, "index": index, "values": values}), true)
    })
}

#[tauri::command(async)]
pub fn list_remove(studio: tauri::State<Studio>, info: Value, data: Value, part: String, at: Value, lang: String)
                   -> Result<Value, StudioError> {
    studio.on_mod(info, data, |sc, p| {
        project::edit(sc, p, "list.remove", json!({"part": part, "at": at, "lang": lang}), true)
    })
}

#[tauri::command(async)]
pub fn list_move(studio: tauri::State<Studio>, info: Value, data: Value, part: String, at: i64, by: i64, lang: String)
                 -> Result<Value, StudioError> {
    studio.on_mod(info, data, |sc, p| {
        project::edit(sc, p, "list.move", json!({"part": part, "at": at, "by": by, "lang": lang}), true)
    })
}

#[tauri::command(async)]
pub fn json_text(studio: tauri::State<Studio>, info: Value, data: Value) -> Result<Value, StudioError> {
    studio.on_mod(info, data, |sc, p| project::edit(sc, p, "json.text", json!({}), false))
}

#[tauri::command(async)]
pub fn json_use(studio: tauri::State<Studio>, info: Value, data: Value, text: String, lang: String)
                -> Result<Value, StudioError> {
    studio.on_mod(info, data, |sc, p| project::edit(sc, p, "json.use", json!({"text": text, "lang": lang}), true))
}

/// A picture of the modder's for a status icon or a skill's cut-in, copied into the mod (never one from a game).
#[tauri::command(async)]
pub fn picture_take(studio: tauri::State<Studio>, src: PathBuf) -> Result<Value, StudioError> {
    studio.busy.check()?;
    let games = studio.profiles.lock().unwrap().clone();
    let slot = studio.project.lock().unwrap();
    let p = slot.as_ref().ok_or_else(|| err("no mod is open"))?;
    refuse_game(&p.folder, &games)?;
    Ok(studio.sidecar.lock().unwrap().call("picture.take", json!({"folder": p.folder, "src": src}), TIMEOUT)?)
}

// ---- the game, the zip ------------------------------------------------------------------------------------------
/// Try it in the game: save, no mistakes, copy into the game's mods folder, switch on, start the game linked to the
/// Studio (1.1: what is saved from then on goes to it). A game already running on that link: nothing started.
#[tauri::command(async)]
pub fn mod_try(app: tauri::AppHandle, studio: tauri::State<Studio>, info: Value, data: Value, profile_id: String)
               -> Result<Value, StudioError> {
    let games = studio.profiles.lock().unwrap().clone();
    let game = studio.game(&profile_id)?;
    let (out, link, mod_dir) = studio.on_mod(info, data, |sc, p| {
        let link = studio.link_for(&game.folder, &p.folder);
        let said = project::try_in_game(sc, &games, p, &profile_id, Some(&link), &mut |exe, folder| {
            std::process::Command::new(exe).current_dir(folder).spawn().map(|_| ())
        })?;
        Ok((json!({"said": said, "project": p.clone()}), link, p.folder.clone()))
    })?;
    studio.start_watch(&app, game.folder.clone(), mod_dir, link);
    Ok(out)
}

/// Make the zip to share: <id>-<version>.zip in `out` (refused while scmk.json has mistakes), the rigs' fills packed in
/// <id>_fills.rpa first.
#[tauri::command(async)]
pub fn mod_zip(studio: tauri::State<Studio>, out: PathBuf) -> Result<Value, StudioError> {
    studio.busy.check()?;
    let games = studio.profiles.lock().unwrap().clone();
    refuse_game(&out, &games)?;
    let slot = studio.project.lock().unwrap();
    let p = slot.as_ref().ok_or_else(|| err("no mod is open"))?;
    // (stage 2) the rigs' fill pictures packed first, in <mod id>_fills.rpa: the zip takes that, never them loose
    studio_core::fills::fills_archive(&p.folder, &p.id)?;
    Ok(studio.sidecar.lock().unwrap().call("mod.zip", json!({"folder": p.folder, "out": out}), LONG_IDLE)?)
}

// ---- converting a mod made without the kit ----------------------------------------------------------------------
/// The Convert window: a preview (write false) or the copy. The copy never goes inside a game folder.
#[tauri::command(async)]
pub fn convert_run(studio: tauri::State<Studio>, src: String, out: String, mod_id: String, write: bool,
                   skip: Vec<String>) -> Result<Value, StudioError> {
    let _job = studio.busy.start("A conversion")?;
    if write {
        let games = studio.profiles.lock().unwrap().clone();
        let dst = if out.trim().is_empty() {
            PathBuf::from(format!("{}_kit", src.trim().trim_end_matches(['\\', '/'])))
        } else {
            PathBuf::from(out.trim())
        };
        refuse_game(&dst, &games).map_err(|_| {
            err(format!("The copy would go in {}, inside a game folder: the Studio never writes there. Choose \
                         another place for it (Put the copy in).", dst.display()))
        })?;
    }
    Ok(studio.sidecar.lock().unwrap().call_long(
        "convert.run", json!({"src": src, "out": out, "mod_id": mod_id, "write": write, "skip": skip}), LONG_IDLE,
        &mut |_| {})?)
}

/// Try it on a converted copy: into the game's mods folder (the original mod switched off there, never deleted),
/// then the game starts. The copy must be outside the game; the only things written in the game are the copy and
/// enabled.json.
#[tauri::command(async)]
pub fn convert_try(studio: tauri::State<Studio>, copy: PathBuf, original: PathBuf, profile_id: String)
                   -> Result<Value, StudioError> {
    let _job = studio.busy.start("Trying the copy")?;
    let games = studio.profiles.lock().unwrap().clone();
    let mut sc = studio.sidecar.lock().unwrap();
    project::try_copy_in_game(&mut sc, &games, &copy, &original, &profile_id, &mut |exe, folder| {
        std::process::Command::new(exe).current_dir(folder).spawn().map(|_| ())
    })
}

/// The kit's own docs: next to the modder download's tools\SCModStudio\app\, else the repo's.
fn docs_dir() -> Option<PathBuf> {
    let app = std::env::current_exe().ok()?.parent()?.to_path_buf();
    let download = app.join("..").join("..").join("..").join("docs");
    if download.join("START_HERE.md").is_file() {
        return Some(download);
    }
    repo_dir().map(|r| r.join("docs")).filter(|d| d.is_dir())
}

/// A How link: one page of the kit's docs ("docs/code/CONVERT.md"), opened with Windows' own viewer. Nothing outside
/// the docs folder, nothing but .md.
#[tauri::command(async)]
pub fn open_doc(rel: String) -> Result<(), StudioError> {
    let docs = docs_dir().ok_or_else(|| err("the kit's docs aren't next to the Studio (the modder download has them)"))?;
    let file = project::resolve_doc(&docs, &rel)?;
    std::process::Command::new("explorer.exe").arg(&file).spawn()
        .map(|_| ()).map_err(|e| err(format!("{} couldn't be opened: {}", file.display(), e)))
}

// ---- machine translation -----------------------------------------------------------------------------------------
#[tauri::command(async)]
pub fn translate_status(studio: tauri::State<Studio>) -> Result<Value, StudioError> {
    Ok(studio.sidecar.lock().unwrap().call("translate.status", json!({}), TIMEOUT)?)
}

#[tauri::command(async)]
pub fn translate_download(app: tauri::AppHandle, studio: tauri::State<Studio>, langs: Vec<String>)
                          -> Result<Value, StudioError> {
    let _job = studio.busy.start("A model download")?;
    Ok(studio.sidecar.lock().unwrap().call_long("translate.download", json!({"langs": langs}), LONG_IDLE,
                                                &mut progress(&app))?)
}

/// Translates the open mod (saved first; refused with mistakes, as the Mod Maker), then opens it again: scmk.json
/// may have new languages.
#[tauri::command(async)]
pub fn translate_run(app: tauri::AppHandle, studio: tauri::State<Studio>, info: Value, data: Value, langs: Vec<String>,
                     profile_id: Option<String>, force: bool) -> Result<Value, StudioError> {
    let _job = studio.busy.start("A translation")?;
    let games = studio.profiles.lock().unwrap().clone();
    let game = match profile_id.as_deref() {
        Some(id) if !id.is_empty() => Some(studio.game(id)?.folder),
        _ => None,
    };
    let mut slot = studio.project.lock().unwrap();
    let p = slot.as_mut().ok_or_else(|| err("no mod is open"))?;
    p.info = info;
    p.data = data;
    let mut sc = studio.sidecar.lock().unwrap();
    let errors = project::save(&mut sc, &games, p)?;
    if !errors.is_empty() {
        return Err(err(format!("Saved, but it has mistakes: fix them first, then translate.\n{}", errors.join("\n"))));
    }
    let r = sc.call_long("translate.run", json!({"folder": p.folder, "langs": langs, "game": game, "force": force}),
                         LONG_IDLE, &mut progress(&app));
    // opened again either way: the languages written before a stop are in the files, and the next Save keeps them
    let folder = p.folder.clone();
    *p = project::open(&mut sc, &folder)?;
    match r {
        Ok(r) => Ok(json!({"written": r["written"], "project": p.clone()})),
        Err(e) => {
            let why = e.to_string();
            let why = if why.starts_with("It stopped") { why } else { format!("It stopped: {}", why) };
            Err(err(format!("{} (what it wrote before is kept: the mod was opened again)", why)))
        }
    }
}

// ---- the game's pictures (previews, by reference) and its index -----------------------------------------------
#[tauri::command(async)]
pub fn game_pictures(studio: tauri::State<Studio>, profile_id: String) -> Result<Vec<String>, StudioError> {
    Ok(pictures::list(&studio.game(&profile_id)?))
}

/// One of the game's pictures, its bytes for a preview (an ArrayBuffer in the window; nothing is written).
#[tauri::command(async)]
pub fn game_picture(studio: tauri::State<Studio>, profile_id: String, name: String)
                    -> Result<tauri::ipc::Response, StudioError> {
    Ok(tauri::ipc::Response::new(pictures::read(&studio.game(&profile_id)?, &name)?))
}

/// One of the open mod's own pictures (assets\<id>\...), for the preview beside the game's.
#[tauri::command(async)]
pub fn mod_picture(studio: tauri::State<Studio>, name: String) -> Result<tauri::ipc::Response, StudioError> {
    let folder = studio.project.lock().unwrap().as_ref().map(|p| p.folder.clone()).ok_or_else(|| err("no mod is open"))?;
    Ok(tauri::ipc::Response::new(pictures::mod_picture(&folder, &name)?))
}

// ---- rigs ----------------------------------------------------------------------------------------------------
#[tauri::command(async)]
pub fn rig_open(studio: tauri::State<Studio>, folder: PathBuf) -> Result<Value, StudioError> {
    studio.busy.check()?;
    rig::open(&mut studio.sidecar.lock().unwrap(), &folder)
}

#[tauri::command(async)]
pub fn rig_new(studio: tauri::State<Studio>, folder: PathBuf, picture: Value, size: Value) -> Result<Value, StudioError> {
    studio.busy.check()?;
    let games = studio.profiles.lock().unwrap().clone();
    rig::new(&mut studio.sidecar.lock().unwrap(), &games, &folder, &picture, &size)
}

#[tauri::command(async)]
pub fn rig_save(studio: tauri::State<Studio>, folder: PathBuf, model: Value, picture: Value)
                -> Result<Vec<String>, StudioError> {
    studio.busy.check()?;
    let games = studio.profiles.lock().unwrap().clone();
    rig::save(&mut studio.sidecar.lock().unwrap(), &games, &folder, &model, &picture)
}

#[tauri::command(async)]
pub fn rig_check(studio: tauri::State<Studio>, folder: PathBuf, model: Value) -> Result<Vec<String>, StudioError> {
    studio.busy.check()?;
    rig::check(&mut studio.sidecar.lock().unwrap(), &folder, &model)
}

/// A rig imported into a new folder (from a rig folder or a Spine skeleton): what the kit leaves out.
#[tauri::command(async)]
pub fn rig_import(studio: tauri::State<Studio>, source: PathBuf, folder: PathBuf, picture: Value, size: Value)
                  -> Result<Value, StudioError> {
    studio.busy.check()?;
    let profiles = studio.profiles.lock().unwrap().clone();
    rig::import(&mut studio.sidecar.lock().unwrap(), &profiles, &source, &folder, &picture, &size)
}

/// A mask the window worked out (its alpha, base64, the rig's size), written into the rig folder as a PNG of one colour.
#[tauri::command(async)]
#[allow(clippy::too_many_arguments)]
pub fn rig_mask_write(studio: tauri::State<Studio>, folder: PathBuf, name: String, w: u32, h: u32, rgb: [u8; 3],
                      alpha: String) -> Result<(), StudioError> {
    studio.busy.check()?;
    let profiles = studio.profiles.lock().unwrap().clone();
    rig::mask_write(&profiles, &folder, &name, w, h, rgb, &alpha)
}

/// A bone's painting (1.3 C), the window's alpha at a quarter of the rig's size, written as paint\<bone>.png.
#[tauri::command(async)]
pub fn rig_paint_write(studio: tauri::State<Studio>, folder: PathBuf, bone: String, w: u32, h: u32, alpha: String)
                       -> Result<(), StudioError> {
    studio.busy.check()?;
    let profiles = studio.profiles.lock().unwrap().clone();
    rig::paint_write(&profiles, &folder, &bone, w, h, &alpha)
}

/// A bone's painting removed (renamed, gone or all erased).
#[tauri::command(async)]
pub fn rig_paint_remove(studio: tauri::State<Studio>, folder: PathBuf, bone: String) -> Result<(), StudioError> {
    studio.busy.check()?;
    let profiles = studio.profiles.lock().unwrap().clone();
    rig::paint_remove(&profiles, &folder, &bone)
}

/// A cut part's fill (stage 2), the window's pixels, written as fill\<name> (`<bone>.png`, or Export the hole's
/// `<bone>_hole.png` and `<bone>_start.png`).
#[tauri::command(async)]
pub fn rig_fill_write(studio: tauri::State<Studio>, folder: PathBuf, name: String, w: u32, h: u32, rgba: String)
                      -> Result<(), StudioError> {
    studio.busy.check()?;
    let profiles = studio.profiles.lock().unwrap().clone();
    rig::fill_write(&profiles, &folder, &name, w, h, &rgba)
}

/// A picture of the person's own used as a cut part's fill: copied to fill\<name> when it is the hole's box's size.
#[tauri::command(async)]
pub fn rig_fill_use(studio: tauri::State<Studio>, folder: PathBuf, bone: String, name: String, from: PathBuf,
                    bx: [u32; 4]) -> Result<(), StudioError> {
    studio.busy.check()?;
    let profiles = studio.profiles.lock().unwrap().clone();
    rig::fill_use(&profiles, &folder, &bone, &name, &from, bx)
}

/// AI fill (stage 2): the checkpoints the person's own ComfyUI has, at the address they set.
#[tauri::command(async)]
pub fn rig_ai_models(studio: tauri::State<Studio>, address: String) -> Result<Value, StudioError> {
    Ok(studio.sidecar.lock().unwrap().call("rig.ai_models", json!({"address": address}), TIMEOUT)?)
}

/// AI fill (stage 2): ComfyUI draws the hole (the window's crop and mask, PNGs in base64); its progress goes to the
/// window as "studio://ai". Runs in the second sidecar, so the rest of the Studio works meanwhile; rig_ai_stop ends it.
#[tauri::command(async)]
pub fn rig_ai_fill(app: tauri::AppHandle, studio: tauri::State<Studio>, address: String, checkpoint: String,
                   words: String, seed: u32, crop: String, mask: String) -> Result<Value, StudioError> {
    let _ = std::fs::remove_file(&studio.ai_stop);
    let params = json!({"address": address, "checkpoint": checkpoint, "words": words, "seed": seed,
                        "crop_png_b64": crop, "mask_png_b64": mask, "cancel_file": studio.ai_stop});
    let r = studio.jobs.lock().unwrap().call_long("rig.ai_fill", params, LONG_IDLE, &mut |p| {
        let _ = app.emit("studio://ai", p);
    });
    let _ = std::fs::remove_file(&studio.ai_stop);
    Ok(r?)
}

/// AI fill (stage 2): the running fill stopped (ComfyUI interrupted; nothing is written).
#[tauri::command(async)]
pub fn rig_ai_stop(studio: tauri::State<Studio>) -> Result<(), StudioError> {
    std::fs::write(&studio.ai_stop, b"stop")
        .map_err(|e| StudioError { message: format!("The AI fill couldn't be stopped: {}", e) })
}

/// The rig's maps.json (1.3 D), the window's text: the paintings at the High, Ultra and Extreme grids' points.
#[tauri::command(async)]
pub fn rig_maps_write(studio: tauri::State<Studio>, folder: PathBuf, text: String) -> Result<(), StudioError> {
    studio.busy.check()?;
    let profiles = studio.profiles.lock().unwrap().clone();
    rig::maps_write(&profiles, &folder, &text)
}

/// The rig's maps.json removed (no painted bone left).
#[tauri::command(async)]
pub fn rig_maps_remove(studio: tauri::State<Studio>, folder: PathBuf) -> Result<(), StudioError> {
    studio.busy.check()?;
    let profiles = studio.profiles.lock().unwrap().clone();
    rig::maps_remove(&profiles, &folder)
}

/// The rig's mesh.json (the mesh step), the window's text: a mesh a quality tier, following the paintings.
#[tauri::command(async)]
pub fn rig_mesh_write(studio: tauri::State<Studio>, folder: PathBuf, text: String) -> Result<(), StudioError> {
    studio.busy.check()?;
    let profiles = studio.profiles.lock().unwrap().clone();
    rig::mesh_write(&profiles, &folder, &text)
}

/// The rig's mesh.json removed (no painted bone left).
#[tauri::command(async)]
pub fn rig_mesh_remove(studio: tauri::State<Studio>, folder: PathBuf) -> Result<(), StudioError> {
    studio.busy.check()?;
    let profiles = studio.profiles.lock().unwrap().clone();
    rig::mesh_remove(&profiles, &folder)
}

/// The rig's kit files exported into an empty folder: the names written.
#[tauri::command(async)]
pub fn rig_export(studio: tauri::State<Studio>, folder: PathBuf, to: PathBuf) -> Result<Vec<String>, StudioError> {
    studio.busy.check()?;
    let profiles = studio.profiles.lock().unwrap().clone();
    rig::export(&mut studio.sidecar.lock().unwrap(), &profiles, &folder, &to)
}

/// What the kit would play after a save of the model, written nowhere (the Rigs section's Preview).
#[tauri::command(async)]
pub fn rig_preview(studio: tauri::State<Studio>, folder: PathBuf, model: Value) -> Result<Value, StudioError> {
    studio.busy.check()?;
    rig::preview(&mut studio.sidecar.lock().unwrap(), &folder, &model)
}

/// The rig's picture, read by reference (the chosen game's, or a file in the rig folder), for the canvas.
#[tauri::command(async)]
pub fn rig_picture(studio: tauri::State<Studio>, profile_id: Option<String>, folder: PathBuf, picture: Value)
                   -> Result<tauri::ipc::Response, StudioError> {
    let game = match profile_id.as_deref() {
        Some(id) if !id.is_empty() => Some(studio.game(id)?),
        _ => None,
    };
    Ok(tauri::ipc::Response::new(rig::picture(game.as_ref(), &folder, &picture)?))
}

/// (1.4.5 part 2) A PSD the modder picked (Bring in a PSD...), its bytes for the window's own reader (psd.ts), or a
/// PNG (Use a picture... for a piece's art): read, never written or kept.
#[tauri::command(async)]
pub fn psd_bytes(path: PathBuf) -> Result<tauri::ipc::Response, StudioError> {
    if !path.extension().is_some_and(|e| e.eq_ignore_ascii_case("psd") || e.eq_ignore_ascii_case("png")) {
        return Err(err("That isn't a .psd file: save it from Krita, Photoshop or GIMP as PSD"));
    }
    let size = std::fs::metadata(&path).map_err(|e| err(format!("That file can't be read: {}", e)))?.len();
    if size > 1 << 30 {
        return Err(err("That PSD is over 1 GB: it can't be brought in"));
    }
    Ok(tauri::ipc::Response::new(std::fs::read(&path).map_err(|e| err(format!("That file can't be read: {}", e)))?))
}

/// (1.4.5 part 2) Write a starting PSD (made by the window, psd.ts: no game pixels in it) where the modder chose: a
/// .psd file, never in a game folder.
#[tauri::command(async)]
pub fn psd_write(studio: tauri::State<Studio>, path: PathBuf, data: String) -> Result<(), StudioError> {
    let games = studio.profiles.lock().unwrap().clone();
    refuse_game(&path, &games)?;
    if !path.extension().is_some_and(|e| e.eq_ignore_ascii_case("psd")) {
        return Err(err("A starting PSD is saved as a .psd file"));
    }
    let bytes = studio_core::masks::from_base64(&data).ok_or_else(|| err("the PSD's bytes aren't base64"))?;
    std::fs::write(&path, bytes).map_err(|e| err(format!("{} couldn't be written: {}", path.display(), e)))
}

/// A game index (game_index.json, made by tools/scmk_game_index.py): the names of the game's numbers and pictures.
#[tauri::command(async)]
pub fn index_load(path: PathBuf) -> Result<Value, StudioError> {
    let text = std::fs::read(&path).map_err(|e| err(format!("That file can't be read: {}", e)))?;
    let v: Value = serde_json::from_slice(&text).map_err(|e| err(format!("That file can't be read: {}", e)))?;
    if !v.is_object() {
        return Err(err("That file can't be read: it isn't a game index"));
    }
    Ok(v)
}
