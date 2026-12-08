//! The live link (1.1): snapshots of the mod's folder, what changed, the push into the game's copy, the link files.
use std::fs;
use std::path::Path;

use serde_json::json;
use studio_core::live::{self, Changes, GameState, Link, Watch};

fn write(root: &Path, rel: &str, data: &[u8]) {
    let p = root.join(rel);
    fs::create_dir_all(p.parent().unwrap()).unwrap();
    fs::write(p, data).unwrap();
}

fn link() -> Link {
    Link { token: "t1".into(), mod_folder: "MyMod".into(), written: 1_800_000_000, studio_pid: 7 }
}

/// A mod folder and a game whose copy of it is the same.
fn mod_and_game(root: &Path) -> (std::path::PathBuf, std::path::PathBuf) {
    let m = root.join("MyMod");
    let g = root.join("Game");
    for (rel, data) in [("scmk.json", &b"{}"[..]), ("rigs/x/skin.json", b"skin 1"), ("img/a.png", b"png 1")] {
        write(&m, rel, data);
        write(&g.join("mods").join("MyMod"), rel, data);
    }
    (m, g)
}

#[test]
fn changes_finds_new_changed_and_removed() {
    let dir = tempfile::tempdir().unwrap();
    let (m, _) = mod_and_game(dir.path());
    let before = live::snapshot(&m);
    assert_eq!(before.keys().cloned().collect::<Vec<_>>(), vec!["img/a.png", "rigs/x/skin.json", "scmk.json"]);
    write(&m, "rigs/x/skin.json", b"skin 2, longer");
    write(&m, "img/b.webp", b"new");
    fs::remove_file(m.join("img/a.png")).unwrap();
    let ch = live::changes(&before, &live::snapshot(&m));
    assert_eq!(ch.changed, vec!["img/b.webp", "rigs/x/skin.json"]);
    assert_eq!(ch.removed, vec!["img/a.png"]);
    let same = live::changes(&live::snapshot(&m), &live::snapshot(&m));
    assert!(same.changed.is_empty() && same.removed.is_empty());
}

#[test]
fn temp_files_are_not_sent() {
    // Review Focus 2: an editor's half-written or lock files never reach the game
    let dir = tempfile::tempdir().unwrap();
    let m = dir.path().join("MyMod");
    for rel in ["~$a.png", "a.png.tmp", ".a.swp", "a.part", "x.crdownload", "s.rpyc", ".git/HEAD", "__pycache__/x.pyc",
                "mod_logs/MyMod.txt", "img/.hidden.png", "img/~lock.webp"] {
        write(&m, rel, b"x");
    }
    write(&m, "img/a.png", b"x");
    assert_eq!(live::snapshot(&m).keys().cloned().collect::<Vec<_>>(), vec!["img/a.png"]);
}

#[test]
fn rename_into_place_is_sent_once() {
    // Review Focus 2: an editor that writes a temporary file and renames it into place: one change, the final name
    let dir = tempfile::tempdir().unwrap();
    let (m, _) = mod_and_game(dir.path());
    let before = live::snapshot(&m);
    write(&m, "img/c.png.tmp", b"half");
    let mid = live::snapshot(&m);
    assert!(live::changes(&before, &mid).changed.is_empty());
    fs::rename(m.join("img/c.png.tmp"), m.join("img/c.png")).unwrap();
    let ch = live::changes(&mid, &live::snapshot(&m));
    assert_eq!(ch.changed, vec!["img/c.png"]);
    assert!(ch.removed.is_empty());
}

#[test]
fn push_copies_only_what_differs() {
    let dir = tempfile::tempdir().unwrap();
    let (m, g) = mod_and_game(dir.path());
    let copy = g.join("mods").join("MyMod");
    write(&m, "rigs/x/skin.json", b"skin 2");
    write(&m, "img/b.webp", b"new");
    let ch = Changes {
        changed: vec!["img/a.png".into(), "img/b.webp".into(), "rigs/x/skin.json".into()],   // a.png: the same bytes
        removed: vec![],
    };
    let sent = live::push(&m, &g, &link(), 1, &ch, &[]).unwrap();
    assert_eq!(sent, vec!["img/b.webp", "rigs/x/skin.json"]);
    assert_eq!(fs::read(copy.join("rigs/x/skin.json")).unwrap(), b"skin 2");
    assert_eq!(fs::read(copy.join("img/b.webp")).unwrap(), b"new");
    let note: serde_json::Value =
        serde_json::from_slice(&fs::read(g.join("scmk_live").join("push-1.json")).unwrap()).unwrap();
    assert_eq!(note["token"], "t1");
    assert_eq!(note["n"], 1);
    assert_eq!(note["mod"], "MyMod");
    assert_eq!(note["files"], serde_json::json!(["img/b.webp", "rigs/x/skin.json"]));
    assert_eq!(note["removed"], serde_json::json!([]));
    // a removed file goes from the game's copy too
    fs::remove_file(m.join("img/a.png")).unwrap();
    let gone = Changes { changed: vec![], removed: vec!["img/a.png".into()] };
    assert_eq!(live::push(&m, &g, &link(), 2, &gone, &[]).unwrap(), vec!["img/a.png"]);
    assert!(!copy.join("img/a.png").exists());
    // nothing differs: nothing sent, no note
    let none = Changes { changed: vec!["scmk.json".into()], removed: vec![] };
    assert!(live::push(&m, &g, &link(), 3, &none, &[]).unwrap().is_empty());
    assert!(!g.join("scmk_live").join("push-3.json").exists());
    // no temporary file left next to the copies
    assert!(fs::read_dir(copy.join("img")).unwrap().all(|e| !e.unwrap().file_name().to_string_lossy().contains("tmp")));
}

#[test]
fn push_holds_back_files_with_mistakes() {
    let dir = tempfile::tempdir().unwrap();
    let (m, g) = mod_and_game(dir.path());
    write(&m, "scmk.json", b"{\"broken\": ");
    write(&m, "img/a.png", b"png 2");
    let ch = Changes { changed: vec!["img/a.png".into(), "scmk.json".into()], removed: vec![] };
    let sent = live::push(&m, &g, &link(), 1, &ch, &["SCMK.json".to_string()]).unwrap();
    assert_eq!(sent, vec!["img/a.png"]);
    assert_eq!(fs::read(g.join("mods/MyMod/scmk.json")).unwrap(), b"{}");
    let note: serde_json::Value =
        serde_json::from_slice(&fs::read(g.join("scmk_live").join("push-1.json")).unwrap()).unwrap();
    assert_eq!(note["files"], serde_json::json!(["img/a.png"]));
}

#[test]
fn link_round_trip() {
    let dir = tempfile::tempdir().unwrap();
    let g = dir.path().join("Game");
    fs::create_dir_all(g.join("scmk_live")).unwrap();
    fs::write(g.join("scmk_live").join("push-9.json"), b"{}").unwrap();      // an earlier link's note
    fs::write(g.join("scmk_live").join("done-9.json"), b"{}").unwrap();
    live::write_link(&g, &link()).unwrap();
    let v: serde_json::Value = serde_json::from_slice(&fs::read(g.join("scmk_live").join("link.json")).unwrap()).unwrap();
    assert_eq!(v, serde_json::json!({"token": "t1", "mod": "MyMod", "written": 1_800_000_000u64, "studio_pid": 7}));
    assert!(!g.join("scmk_live").join("push-9.json").exists());                // a new link starts clean
    assert!(!g.join("scmk_live").join("done-9.json").exists());
    assert_eq!(live::read_link(&g), Some(link()));
    // the kit's heartbeat and answer
    fs::write(g.join("scmk_live").join("state.json"),
              br#"{"token": "t1", "time": 100.5, "mod": "MyMod", "where": "replay", "seq": 3}"#).unwrap();
    let st: GameState = live::read_state(&g).unwrap();
    assert_eq!((st.token.as_str(), st.time, st.mod_folder.as_str(), st.place.as_str(), st.seq),
               ("t1", 100.5, "MyMod", "replay", 3));
    fs::write(g.join("scmk_live").join("done-3.json"), br#"{"n": 3, "state": "applied"}"#).unwrap();
    assert_eq!(live::read_answer(&g, 3).unwrap()["state"], "applied");
    assert!(live::read_answer(&g, 4).is_none());
    live::remove_link(&g);
    assert!(!g.join("scmk_live").join("link.json").exists());
}

#[test]
fn alive_is_under_three_seconds() {
    let st = GameState { token: "t1".into(), time: 100.0, mod_folder: "MyMod".into(), place: "play".into(), seq: 0 };
    assert!(live::alive(&st, 100.0));
    assert!(live::alive(&st, 102.9));
    assert!(!live::alive(&st, 103.1));
}

// ---- the watch: what the Studio does while linked, one look every 250 ms ------------------------------------------
fn heartbeat(g: &Path, time: f64, place: &str) {
    fs::write(g.join("scmk_live").join("state.json"),
              serde_json::to_vec(&json!({"token": "t1", "time": time, "mod": "MyMod", "where": place, "seq": 0})).unwrap())
        .unwrap();
}

fn watching(root: &Path) -> (Watch, std::path::PathBuf, std::path::PathBuf) {
    let (m, g) = mod_and_game(root);
    live::write_link(&g, &link()).unwrap();
    let w = Watch::new(&g, &m, link(), 1000.0);
    (w, m, g)
}

fn no_check() -> impl FnMut() -> Option<String> {
    || None
}

#[test]
fn watch_waits_for_the_game_then_links() {
    let dir = tempfile::tempdir().unwrap();
    let (mut w, _, g) = watching(dir.path());
    assert_eq!(w.step(1000.0, &mut no_check()), (vec![json!({"state": "waiting"})], true));
    assert_eq!(w.step(1000.25, &mut no_check()), (vec![], true));                // said once
    heartbeat(&g, 1001.0, "menu");
    assert_eq!(w.step(1001.0, &mut no_check()), (vec![json!({"state": "linked"})], true));
    assert_eq!(w.step(1001.25, &mut no_check()), (vec![], true));
}

#[test]
fn watch_sends_after_half_a_second_of_quiet() {
    let dir = tempfile::tempdir().unwrap();
    let (mut w, m, g) = watching(dir.path());
    heartbeat(&g, 1000.0, "play");
    w.step(1000.0, &mut no_check());
    write(&m, "img/a.png", b"png 2, saved");
    assert_eq!(w.step(1000.25, &mut no_check()).0, Vec::<serde_json::Value>::new());                     // seen, not quiet yet
    assert_eq!(w.step(1000.5, &mut no_check()).0, Vec::<serde_json::Value>::new());
    let (ev, go) = w.step(1000.8, &mut no_check());
    assert!(go);
    assert_eq!(ev, vec![json!({"state": "linked", "n": 1, "sent": ["img/a.png"]})]);
    assert!(g.join("scmk_live").join("push-1.json").is_file());
    assert_eq!(w.step(1001.0, &mut no_check()).0, Vec::<serde_json::Value>::new());                      // sent once
    fs::write(g.join("scmk_live").join("done-1.json"),
              br#"{"token": "t1", "n": 1, "state": "applied", "files": {"img/a.png": "picture"}, "said": []}"#).unwrap();
    let (ev, _) = w.step(1001.25, &mut no_check());
    assert_eq!(ev.len(), 1);
    assert_eq!((ev[0]["n"].clone(), ev[0]["answer"]["state"].clone()), (json!(1), json!("applied")));
    assert_eq!(w.step(1001.5, &mut no_check()).0, Vec::<serde_json::Value>::new());                      // answered once
}

#[test]
fn watch_holds_back_scmk_json_with_mistakes() {
    let dir = tempfile::tempdir().unwrap();
    let (mut w, m, g) = watching(dir.path());
    heartbeat(&g, 1000.0, "play");
    w.step(1000.0, &mut no_check());
    write(&m, "scmk.json", b"{\"rules\": [1]}");
    write(&m, "img/a.png", b"png 2, saved");
    w.step(1000.25, &mut no_check());
    let mut asked = 0;
    let (ev, _) = w.step(1000.8, &mut || {
        asked += 1;
        Some("rules 1: no such event".to_string())
    });
    assert_eq!(ev, vec![json!({"state": "linked", "n": 1, "sent": ["img/a.png"], "held": ["scmk.json"],
                               "mistake": "rules 1: no such event"})]);
    assert_eq!(fs::read(g.join("mods/MyMod/scmk.json")).unwrap(), b"{}");      // the game keeps its good one
    assert_eq!(w.step(1001.0, &mut || panic!("asked again for the same files")).0, Vec::<serde_json::Value>::new());
    assert_eq!(asked, 1);
    write(&m, "scmk.json", b"{\"rules\": []}");                                  // fixed
    w.step(1001.25, &mut no_check());
    let (ev, _) = w.step(1001.8, &mut no_check());
    assert_eq!(ev, vec![json!({"state": "linked", "n": 2, "sent": ["scmk.json"]})]);
    assert_eq!(fs::read(g.join("mods/MyMod/scmk.json")).unwrap(), b"{\"rules\": []}");
}

#[test]
fn watch_no_answer_is_not_linked() {
    // Review Focus 5: the game closed while a change was on its way
    let dir = tempfile::tempdir().unwrap();
    let (mut w, m, g) = watching(dir.path());
    heartbeat(&g, 1000.0, "play");
    w.step(1000.0, &mut no_check());
    write(&m, "img/a.png", b"png 2, saved");
    w.step(1000.25, &mut no_check());
    w.step(1000.8, &mut no_check());
    heartbeat(&g, 1002.0, "play");
    assert_eq!(w.step(1002.0, &mut no_check()), (vec![], true));
    assert_eq!(w.step(1005.9, &mut no_check()),
               (vec![json!({"state": "not linked", "n": 1, "answer": null})], false));
}

#[test]
fn watch_game_gone_is_not_linked() {
    let dir = tempfile::tempdir().unwrap();
    let (mut w, _, g) = watching(dir.path());
    heartbeat(&g, 1000.0, "play");
    w.step(1000.0, &mut no_check());
    assert_eq!(w.step(1004.0, &mut no_check()), (vec![json!({"state": "waiting"})], true));   // a late heartbeat
    assert_eq!(w.step(1005.1, &mut no_check()), (vec![json!({"state": "not linked"})], false));
}

#[test]
fn watch_reloading_waits_longer() {
    // Ren'Py's reload stops the heartbeat for a while: the kit says so first
    let dir = tempfile::tempdir().unwrap();
    let (mut w, m, g) = watching(dir.path());
    heartbeat(&g, 1000.0, "play");
    w.step(1000.0, &mut no_check());
    write(&m, "scmk.json", b"{\"rules\": []}");
    w.step(1000.25, &mut no_check());
    assert_eq!(w.step(1000.8, &mut no_check()).0[0]["n"], 1);
    heartbeat(&g, 1001.0, "reloading");
    assert_eq!(w.step(1001.0, &mut no_check()), (vec![json!({"state": "waiting"})], true));
    assert_eq!(w.step(1040.0, &mut no_check()), (vec![], true));                // no answer, no heartbeat: reloading
    heartbeat(&g, 1041.0, "play");
    assert_eq!(w.step(1041.0, &mut no_check()), (vec![json!({"state": "linked"})], true));
    assert_eq!(w.step(1043.0, &mut no_check()), (vec![], true));                // the answer comes with its first tick
    fs::write(g.join("scmk_live").join("done-1.json"), br#"{"n": 1, "state": "applied"}"#).unwrap();
    assert_eq!(w.step(1043.25, &mut no_check()).0[0]["answer"]["state"], "applied");
}

#[test]
fn watch_goes_on_from_the_games_last_note() {
    // a watch started again on a game that runs on the link (Try it while it runs): its notes go on from the kit's
    // last one, which would skip lower numbers
    let dir = tempfile::tempdir().unwrap();
    let (m, g) = mod_and_game(dir.path());
    live::write_link(&g, &link()).unwrap();
    fs::write(g.join("scmk_live").join("state.json"),
              br#"{"token": "t1", "time": 1000.0, "mod": "MyMod", "where": "play", "seq": 4}"#).unwrap();
    assert_eq!(Watch::new(&g, &m, link(), 1000.0).next_n, 5);
    let other = Link { token: "t2".into(), ..link() };
    assert_eq!(Watch::new(&g, &m, other, 1000.0).next_n, 1);                     // another link's game: from 1
}

#[test]
fn watch_push_before_the_first_heartbeat_waits() {
    // review of 1.1, Important 2: a save while the game is still starting isn't "didn't answer" after 5 s
    let dir = tempfile::tempdir().unwrap();
    let (mut w, m, g) = watching(dir.path());
    w.step(1000.0, &mut no_check());
    write(&m, "img/a.png", b"png 2, saved");
    w.step(1000.25, &mut no_check());
    assert_eq!(w.step(1000.8, &mut no_check()).0[0]["n"], 1);
    assert_eq!(w.step(1020.0, &mut no_check()), (vec![], true));                // 19 s on, still starting
    heartbeat(&g, 1030.0, "menu");
    assert_eq!(w.step(1030.0, &mut no_check()), (vec![json!({"state": "linked"})], true));
    assert_eq!(w.step(1032.0, &mut no_check()), (vec![], true));
    fs::write(g.join("scmk_live").join("done-1.json"), br#"{"n": 1, "state": "applied"}"#).unwrap();
    assert_eq!(w.step(1032.25, &mut no_check()).0[0]["answer"]["state"], "applied");
}

#[test]
fn watch_reads_an_answer_at_the_limit() {
    // review of 1.1: an answer there when the 5 s run out is read, not lost to "didn't answer"
    let dir = tempfile::tempdir().unwrap();
    let (mut w, m, g) = watching(dir.path());
    heartbeat(&g, 1000.0, "play");
    w.step(1000.0, &mut no_check());
    write(&m, "img/a.png", b"png 2, saved");
    w.step(1000.25, &mut no_check());
    w.step(1000.8, &mut no_check());
    heartbeat(&g, 1005.0, "play");
    fs::write(g.join("scmk_live").join("done-1.json"), br#"{"n": 1, "state": "applied"}"#).unwrap();
    let (ev, go) = w.step(1005.9, &mut no_check());
    assert!(go);
    assert_eq!(ev[0]["answer"]["state"], "applied");
}

#[test]
fn push_reports_a_file_it_cannot_read() {
    // review of 1.1, Important 5: a file an editor holds while it is read isn't counted as sent; the rest go
    let dir = tempfile::tempdir().unwrap();
    let (m, g) = mod_and_game(dir.path());
    fs::create_dir_all(m.join("img/held.png")).unwrap();                         // stands in for a file that can't be read
    write(&m, "img/a.png", b"png 2");
    let ch = Changes { changed: vec!["img/a.png".into(), "img/held.png".into()], removed: vec![] };
    let p = live::push_files(&m, &g, &link(), 1, &ch, &[]).unwrap();
    assert_eq!(p.sent, vec!["img/a.png"]);
    assert_eq!(p.missed, vec!["img/held.png"]);
}

#[test]
fn link_for_reattaches_to_a_running_game() {
    // review of 1.1, Important 3b: the watch gave up while the game still runs on its link: Try it takes that link
    // again (that game listens to it), not a new one that would start a second game
    let dir = tempfile::tempdir().unwrap();
    let (_, g) = mod_and_game(dir.path());
    let fresh = live::link_for(&g, "MyMod", None, 1000.0);
    assert_ne!(fresh.token, "t1");
    assert_eq!((fresh.mod_folder.as_str(), fresh.written), ("MyMod", 1000));
    assert_eq!(live::link_for(&g, "MyMod", Some(&link()), 1000.0).token, "t1");       // the watch's own
    live::write_link(&g, &link()).unwrap();
    heartbeat(&g, 1000.0, "play");
    assert_eq!(live::link_for(&g, "mymod", None, 1001.0).token, "t1");               // the running game's
    assert_ne!(live::link_for(&g, "OtherMod", None, 1001.0).token, "t1");            // another mod: a new link
    assert_ne!(live::link_for(&g, "MyMod", None, 1010.0).token, "t1");               // that game is gone
}

#[test]
fn watch_never_linked_gives_up_after_two_minutes() {
    let dir = tempfile::tempdir().unwrap();
    let (mut w, _, _) = watching(dir.path());
    w.step(1000.0, &mut no_check());
    assert_eq!(w.step(1119.0, &mut no_check()), (vec![], true));                // a slow PC's start
    assert_eq!(w.step(1121.0, &mut no_check()), (vec![json!({"state": "not linked"})], false));
}
