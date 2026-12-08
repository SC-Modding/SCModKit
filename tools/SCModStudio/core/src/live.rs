//! The live link to a game Try it started (1.1): all through files in `<game>\scmk_live\`, never a port.
//! - `link.json` (written here just before Try it starts the game): the token, the mod's folder name, when;
//! - `state.json` (the kit's heartbeat, every second): where the game is and the last note it applied;
//! - `push-<n>.json` (written here): the files just copied into the game's copy of the mod;
//! - `done-<n>.json` (the kit's answer): what it did with each.
//! Only changed files are copied, each written next to its place and renamed into it; an editor's temporary files
//! never go. Plain `std::fs`: the watcher polls (no new dependency).
use std::collections::BTreeMap;
use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::time::SystemTime;

use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

/// Every file of a mod's folder that may go to the game: its path (relative, with "/") -> (size, last change).
pub type Snapshot = BTreeMap<String, (u64, SystemTime)>;

/// What changed between two snapshots, sorted.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Changes {
    pub changed: Vec<String>,
    pub removed: Vec<String>,
}

/// `link.json`: written by Try it, read by the kit at the game's start.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Link {
    pub token: String,
    #[serde(rename = "mod")]
    pub mod_folder: String,
    pub written: u64,
    pub studio_pid: u32,
}

/// `state.json`: the kit's heartbeat.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct GameState {
    pub token: String,
    pub time: f64,
    #[serde(rename = "mod")]
    pub mod_folder: String,
    #[serde(rename = "where")]
    pub place: String,
    pub seq: u64,
}

/// The link's folder in a game.
pub fn dir(game: &Path) -> PathBuf {
    game.join("scmk_live")
}

/// The game's copy of the mod.
pub fn game_copy(game: &Path, mod_folder: &str) -> PathBuf {
    game.join("mods").join(mod_folder)
}

const SKIP_DIRS: [&str; 3] = [".git", "__pycache__", "mod_logs"];

/// A name that never goes to the game: an editor's temporary or lock file, a hidden file, Ren'Py's compiled scripts.
pub fn skipped(name: &str) -> bool {
    let low = name.to_lowercase();
    name.starts_with('~')
        || name.starts_with('.')
        || [".tmp", ".part", ".swp", ".crdownload", ".rpyc", ".rpymc"].iter().any(|e| low.ends_with(e))
}

/// The mod's folder now.
pub fn snapshot(folder: &Path) -> Snapshot {
    let mut out = Snapshot::new();
    walk(folder, "", &mut out);
    out
}

fn walk(dir: &Path, prefix: &str, out: &mut Snapshot) {
    let Ok(entries) = fs::read_dir(dir) else { return };
    for e in entries.flatten() {
        let name = e.file_name().to_string_lossy().into_owned();
        let Ok(kind) = e.file_type() else { continue };
        if kind.is_dir() {
            if !SKIP_DIRS.contains(&name.as_str()) && !name.starts_with('.') {
                walk(&e.path(), &format!("{}{}/", prefix, name), out);
            }
        } else if kind.is_file() && !skipped(&name) {
            if let Ok(meta) = e.metadata() {
                let when = meta.modified().unwrap_or(SystemTime::UNIX_EPOCH);
                out.insert(format!("{}{}", prefix, name), (meta.len(), when));
            }
        }
    }
}

/// What is new or changed in `new`, and what is gone from it.
pub fn changes(old: &Snapshot, new: &Snapshot) -> Changes {
    Changes {
        changed: new.iter().filter(|(k, v)| old.get(*k) != Some(*v)).map(|(k, _)| k.clone()).collect(),
        removed: old.keys().filter(|k| !new.contains_key(*k)).cloned().collect(),
    }
}

fn rel_path(root: &Path, rel: &str) -> PathBuf {
    rel.split('/').filter(|p| !p.is_empty() && *p != "." && *p != "..").fold(root.to_path_buf(), |p, c| p.join(c))
}

/// Written next to its place, then renamed into it: a reader never sees half of it.
fn write_whole(path: &Path, data: &[u8]) -> io::Result<()> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)?;
    }
    let mut tmp = path.as_os_str().to_owned();
    tmp.push(".scmk-tmp");
    let tmp = PathBuf::from(tmp);
    fs::write(&tmp, data)?;
    fs::rename(&tmp, path).or_else(|e| {
        let _ = fs::remove_file(&tmp);
        Err(e)
    })
}

/// A new link: the folder's files of an earlier one go, then `link.json`.
pub fn write_link(game: &Path, link: &Link) -> io::Result<()> {
    let d = dir(game);
    if d.is_dir() {
        for e in fs::read_dir(&d)?.flatten() {
            if e.file_type().map(|t| t.is_file()).unwrap_or(false) {
                let _ = fs::remove_file(e.path());
            }
        }
    }
    write_whole(&d.join("link.json"), &serde_json::to_vec(link).map_err(io::Error::other)?)
}

/// The link the game was started with, if it is still there.
pub fn read_link(game: &Path) -> Option<Link> {
    serde_json::from_slice(&fs::read(dir(game).join("link.json")).ok()?).ok()
}

/// The link ends (the Studio closes): the kit stops listening when it sees `link.json` gone. A game that isn't
/// running leaves nothing behind.
pub fn remove_link(game: &Path) {
    let d = dir(game);
    let _ = fs::remove_file(d.join("link.json"));
    if !read_state(game).map(|s| alive(&s, now())).unwrap_or(false) {
        let _ = fs::remove_dir_all(&d);
    }
}

/// Seconds since 1970, as the kit's heartbeat writes them.
pub fn now() -> f64 {
    SystemTime::now().duration_since(SystemTime::UNIX_EPOCH).map(|t| t.as_secs_f64()).unwrap_or(0.0)
}

/// The kit's last heartbeat.
pub fn read_state(game: &Path) -> Option<GameState> {
    serde_json::from_slice(&fs::read(dir(game).join("state.json")).ok()?).ok()
}

/// The game is running and linked: its heartbeat is under three seconds old.
pub fn alive(state: &GameState, now: f64) -> bool {
    (now - state.time).abs() < 3.0
}

/// The changed files copied into the game's copy of the mod (only those whose bytes differ, none in `hold`), the
/// removed ones deleted there, and the note `push-<n>.json` when anything went. The paths sent, changed then removed.
pub fn push(mod_dir: &Path, game: &Path, link: &Link, n: u64, ch: &Changes, hold: &[String]) -> io::Result<Vec<String>> {
    push_files(mod_dir, game, link, n, ch, hold).map(|p| p.sent)
}

/// What a push did: the paths sent (in the note), and those it couldn't read or copy (in use by an editor, say),
/// to be tried again.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Pushed {
    pub sent: Vec<String>,
    pub missed: Vec<String>,
}

/// `push`, saying also what couldn't go. A file that fails doesn't stop the others; the note lists what went.
pub fn push_files(mod_dir: &Path, game: &Path, link: &Link, n: u64, ch: &Changes, hold: &[String]) -> io::Result<Pushed> {
    let held = |p: &str| hold.iter().any(|h| h.eq_ignore_ascii_case(p));
    let copy = game_copy(game, &link.mod_folder);
    let (mut files, mut missed) = (Vec::new(), Vec::new());
    for p in ch.changed.iter().filter(|p| !held(p)) {
        let src = rel_path(mod_dir, p);
        let Ok(data) = fs::read(&src) else {
            missed.push(p.clone());
            continue;
        };
        let dst = rel_path(&copy, p);
        if fs::read(&dst).map(|old| old == data).unwrap_or(false) {
            continue;
        }
        match write_whole(&dst, &data) {
            Ok(()) => files.push(p.clone()),
            Err(_) => missed.push(p.clone()),
        }
    }
    let mut removed = Vec::new();
    for p in ch.removed.iter().filter(|p| !held(p)) {
        let dst = rel_path(&copy, p);
        if dst.is_file() {
            match fs::remove_file(&dst) {
                Ok(()) => removed.push(p.clone()),
                Err(_) => missed.push(p.clone()),
            }
        }
    }
    if !files.is_empty() || !removed.is_empty() {
        let note = json!({"token": link.token, "n": n, "mod": link.mod_folder, "files": files, "removed": removed});
        write_whole(&dir(game).join(format!("push-{}.json", n)), &serde_json::to_vec(&note).map_err(io::Error::other)?)?;
    }
    Ok(Pushed { sent: files.into_iter().chain(removed).collect(), missed })
}

/// The link for Try it of the mod in `mod_folder`: the watch's own (`current`, the same game and mod), else that of
/// a game still running on its link for this mod (the watch gave up, the game didn't), else a new one.
pub fn link_for(game: &Path, mod_folder: &str, current: Option<&Link>, now: f64) -> Link {
    let token = current.map(|l| l.token.clone()).or_else(|| {
        let l = read_link(game).filter(|l| l.mod_folder.eq_ignore_ascii_case(mod_folder))?;
        read_state(game).filter(|s| s.token == l.token && alive(s, now)).map(|_| l.token)
    });
    Link {
        token: token.unwrap_or_else(|| format!("{:x}{:x}", std::process::id(), (now * 1e6) as u64)),
        mod_folder: mod_folder.to_string(),
        written: now as u64,
        studio_pid: std::process::id(),
    }
}

/// The kit's answer to note `n`, once it is there.
pub fn read_answer(game: &Path, n: u64) -> Option<Value> {
    serde_json::from_slice(&fs::read(dir(game).join(format!("done-{}.json", n))).ok()?).ok()
}

/// A save is sent once the folder has been quiet this long (an editor's save of several files is one change).
pub const QUIET: f64 = 0.5;
/// No heartbeat for this long: the game is gone (closed or crashed).
pub const GONE: f64 = 5.0;
/// ... while the kit said it is reloading the scripts (save, restart, load).
pub const GONE_RELOADING: f64 = 60.0;
/// The game started by Try it must link within this long (the kit's own limit for a fresh link.json).
pub const FIRST: f64 = 120.0;
/// A note the kit doesn't answer within this long, the game not reloading: the game didn't answer.
pub const ANSWER: f64 = 5.0;

/// The files the Studio checks before they go (a mistake there switches the mod off in the game).
fn checked(p: &str) -> bool {
    p.eq_ignore_ascii_case("scmk.json") || p.eq_ignore_ascii_case("mod.json")
}

struct Waiting {
    n: u64,
    since: f64,
    answer: Option<Value>,
}

/// The link while it lasts: one `step` every 250 ms gives the window its events (`studio://live`). Each event has
/// "state" ("linked", "waiting" for the game, or "not linked") and, as it happens: "n" and "sent" (a note sent),
/// "held" and "mistake" (scmk.json or mod.json held back), "answer" (the kit's answer; null: the game didn't answer),
/// "error". A step that returns false ends the link.
pub struct Watch {
    pub game: PathBuf,
    pub mod_dir: PathBuf,
    pub link: Link,
    pub next_n: u64,
    last: Snapshot,       // what the game's copy has, as sent
    seen: Snapshot,       // the folder as last looked at
    seen_at: f64,         // ... unchanged since
    done: Snapshot,       // the folder as last sent (or held): not looked at again until it changes
    waiting: Vec<Waiting>,
    started: f64,
    last_alive: Option<f64>,
    reloading: bool,
    state: &'static str,
}

impl Watch {
    pub fn new(game: &Path, mod_dir: &Path, link: Link, now: f64) -> Watch {
        let snap = snapshot(mod_dir);
        // a game already on this link: its notes go on from the kit's last one (it skips numbers it has seen)
        let next_n = read_state(game).filter(|s| s.token == link.token).map(|s| s.seq + 1).unwrap_or(1);
        Watch {
            game: game.to_path_buf(),
            mod_dir: mod_dir.to_path_buf(),
            link,
            next_n,
            last: snap.clone(),
            seen: snap.clone(),
            seen_at: now,
            done: snap,
            waiting: Vec::new(),
            started: now,
            last_alive: None,
            reloading: false,
            state: "",
        }
    }

    /// One look: the game's heartbeat, the kit's answers, the mod's folder. `check` gives the first mistake of the
    /// mod as saved (None: none); it is asked only when scmk.json or mod.json changed.
    pub fn step(&mut self, now: f64, check: &mut dyn FnMut() -> Option<String>) -> (Vec<Value>, bool) {
        let mut ev = Vec::new();
        let beat = read_state(&self.game).filter(|s| s.token == self.link.token);
        let alive_now = beat.as_ref().map(|s| alive(s, now)).unwrap_or(false);
        if let Some(s) = &beat {
            self.reloading = s.place == "reloading";
        }
        if alive_now {
            self.last_alive = Some(now);
        }
        let state = if alive_now && !self.reloading { "linked" } else { "waiting" };
        let mut changed = None;
        if state != self.state {
            if state == "linked" {
                for w in self.waiting.iter_mut() {
                    w.since = now;                  // back from a reload: its answer comes with the kit's first tick
                }
            }
            self.state = state;
            changed = Some(json!({"state": state}));
        }
        // the kit's answers ("waiting" in a gallery replay, then the last one), read before any time runs out
        let mut answers = Vec::new();
        for w in self.waiting.iter_mut() {
            if let Some(a) = read_answer(&self.game, w.n) {
                if w.answer.as_ref() != Some(&a) {
                    answers.push(json!({"state": state, "n": w.n, "answer": a}));
                    w.answer = Some(a);
                }
            }
        }
        self.waiting.retain(|w| w.answer.as_ref().map(|a| a["state"] == "waiting").unwrap_or(true));
        // gone: closed, crashed, or never started
        let gone = match self.last_alive {
            None => now - self.started > FIRST,
            Some(t) => now - t > if self.reloading { GONE_RELOADING } else { GONE },
        };
        if self.reloading || self.last_alive.is_none() {
            // reloading, or still starting: the kit reads the notes once it is there
            for w in self.waiting.iter_mut() {
                w.since = now;
            }
        }
        let unanswered = self.waiting.iter().find(|w| w.answer.is_none() && now - w.since > ANSWER).map(|w| w.n);
        if gone || unanswered.is_some() {
            let mut e = json!({"state": "not linked"});
            if let Some(w) = unanswered.or_else(|| self.waiting.iter().find(|w| w.answer.is_none()).map(|w| w.n)) {
                e["n"] = json!(w);
                e["answer"] = Value::Null;
            }
            ev.extend(answers);
            ev.push(e);
            return (ev, false);
        }
        ev.extend(changed);
        ev.extend(answers);
        // the mod's folder: sent once quiet
        let snap = snapshot(&self.mod_dir);
        if snap != self.seen {
            self.seen = snap;
            self.seen_at = now;
            return (ev, true);
        }
        if self.seen == self.done || now - self.seen_at < QUIET {
            return (ev, true);
        }
        let ch = changes(&self.last, &self.seen);
        let touched: Vec<String> = ch.changed.iter().chain(&ch.removed).filter(|p| checked(p)).cloned().collect();
        let mistake = if touched.is_empty() { None } else { check() };
        let hold = if mistake.is_some() { touched } else { Vec::new() };
        match push_files(&self.mod_dir, &self.game, &self.link, self.next_n, &ch, &hold) {
            Ok(Pushed { sent, missed }) => {
                if !sent.is_empty() || (mistake.is_some() && missed.is_empty()) {
                    let mut e = json!({"state": state, "sent": sent});
                    if !sent.is_empty() {
                        e["n"] = json!(self.next_n);
                        self.waiting.push(Waiting { n: self.next_n, since: now, answer: None });
                        self.next_n += 1;
                    }
                    if let Some(m) = mistake {
                        e["held"] = json!(hold);
                        e["mistake"] = json!(m);
                    }
                    ev.push(e);
                }
                // what the game has now: all but the held files (they go once fixed) and those that couldn't be
                // read or copied (tried again at the next look, until they go)
                let mut last = self.seen.clone();
                for h in hold.iter().chain(&missed) {
                    match self.last.get(h) {
                        Some(v) => last.insert(h.clone(), *v),
                        None => last.remove(h),
                    };
                }
                self.last = last;
                if missed.is_empty() {
                    self.done = self.seen.clone();
                }
            }
            Err(e) => {
                self.done = self.seen.clone();
                ev.push(json!({"state": state, "error": format!("couldn't copy into the game: {}", e)}));
            }
        }
        (ev, true)
    }
}
