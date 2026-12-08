//! sc-mod-studio.exe --selftest: checks the Studio without opening a window. Each step prints "<step>: ok" or
//! "<step>: FAILED <why>"; the lines also go to %TEMP%\scmk_studio_selftest.txt. Exit code 0 only when all are ok.
use std::fs;
use std::path::{Path, PathBuf};

use serde_json::json;
use studio_core::live;
use studio_core::profiles;
use studio_core::project::{self, TIMEOUT};
use studio_core::sidecar::Sidecar;

use crate::commands::sidecar_cmd;

const TEMPLATES: [&str; 3] = ["NoCodeRules", "NoCodeBalance", "NoCodePictures"];

fn step(lines: &mut Vec<String>, name: &str, result: Result<(), String>) {
    lines.push(match result {
        Ok(()) => format!("{}: ok", name),
        Err(why) => format!("{}: FAILED {}", name, why),
    });
}

fn a_game(root: &Path) -> std::io::Result<PathBuf> {
    let g = root.join("A Game");
    fs::create_dir_all(g.join("game"))?;
    fs::create_dir_all(g.join("renpy"))?;
    fs::write(g.join("AGame.exe"), b"")?;
    Ok(g)
}

/// An old mod made without the kit: one setting at the top, one game function it patches (the Mod Maker's SelfOld).
fn self_old(root: &Path) -> std::io::Result<PathBuf> {
    let old = root.join("SelfOld");
    fs::create_dir_all(&old)?;
    fs::write(old.join("mod.json"), r#"{"name": "Self Old", "version": "1.0", "author": "selftest"}"#)?;
    fs::write(old.join("old.rpy"), "init -1 python:\n    SELF_COST = 5\n\ninit 10 python:\n    _self_keep = Hero.rest\n\n    def _self_rest(self):\n        return _self_keep(self)\n\n    Hero.rest = _self_rest\n")?;
    Ok(old)
}

pub fn run() -> i32 {
    let root = std::env::temp_dir().join(format!("scmk_studio_selftest_{}", std::process::id()));
    let _ = fs::remove_dir_all(&root);
    let _ = fs::create_dir_all(&root);
    let mut sc = Sidecar::new(sidecar_cmd());
    let mut lines = Vec::new();

    let ping = sc.call("ping", json!({}), TIMEOUT).map_err(|e| e.to_string());
    step(&mut lines, "sidecar", ping.map(|_| ()));
    for t in TEMPLATES {
        let r = project::new_mod(&mut sc, &[], t, &format!("Self{}", &t[6..]), "", "selftest", &root)
            .map_err(|e| e.message)
            .and_then(|p| if p.errors.is_empty() { Ok(()) } else { Err(p.errors.join("; ")) });
        step(&mut lines, &format!("new {}", t), r);
    }
    let opened = project::open(&mut sc, &root.join("SelfRules")).map_err(|e| e.message);
    step(&mut lines, "open SelfRules", opened.map(|_| ()));
    let refused = a_game(&root).map_err(|e| e.to_string()).and_then(|g| {
        let games = vec![profiles::detect(&g).ok_or("the test game isn't seen as a game")?];
        match project::new_mod(&mut sc, &games, "NoCodeRules", "SelfInGame", "", "selftest", &g.join("mods")) {
            Err(_) if !g.join("mods").exists() => Ok(()),
            Err(_) => Err("refused, but something was written".into()),
            Ok(_) => Err("a mod was made inside the game folder".into()),
        }
    });
    step(&mut lines, "a mod inside a game folder is refused", refused);

    // the live link (1.1): Try it writes the link before the game starts, and a file saved after it goes to the game
    let linked = a_game(&root).map_err(|e| e.to_string()).and_then(|g| {
        let games = vec![profiles::detect(&g).ok_or("the test game isn't seen as a game")?];
        let mut p = project::open(&mut sc, &root.join("SelfRules")).map_err(|e| e.message)?;
        let link = live::Link { token: "selftest".into(), mod_folder: "SelfRules".into(), written: live::now() as u64,
                                studio_pid: std::process::id() };
        let mut linked_at_start = false;
        project::try_in_game(&mut sc, &games, &mut p, &games[0].id, Some(&link), &mut |_, _| {
            linked_at_start = live::read_link(&g).as_ref() == Some(&link);
            Ok(())
        })
        .map_err(|e| e.message)?;
        if !linked_at_start {
            return Err("no link.json when the game started".into());
        }
        let mut watch = live::Watch::new(&g, &root.join("SelfRules"), link, 1000.0);
        watch.step(1000.0, &mut || None);
        fs::write(root.join("SelfRules").join("selftest_saved.txt"), b"saved").map_err(|e| e.to_string())?;
        watch.step(1000.25, &mut || None);
        let (events, _) = watch.step(1000.8, &mut || None);
        let note = g.join("scmk_live").join("push-1.json");
        if note.is_file() && g.join("mods").join("SelfRules").join("selftest_saved.txt").is_file() {
            Ok(())
        } else {
            Err(format!("nothing went to the game: {:?}", events))
        }
    });
    step(&mut lines, "live link", linked);

    // the Mod Maker's own lines: the translation libraries are there, and Convert makes a copy of an old mod
    let translate = sc.call("translate.status", json!({}), TIMEOUT).map_err(|e| e.to_string()).and_then(|r| {
        match r["engine"].as_str() {
            None => Ok(()),
            Some(why) => Err(why.to_string()),
        }
    });
    step(&mut lines, "translate", translate);
    // the guided Convert (1.0.6): the preview lists its changes by id, and an unticked one stays as it was in the copy
    let convert = self_old(&root).map_err(|e| e.to_string()).and_then(|old| {
        let p = sc
            .call("convert.run", json!({"src": old, "out": "", "mod_id": "", "write": false, "skip": []}), project::LONG_IDLE)
            .map_err(|e| e.to_string())?;
        let ids: Vec<&str> = p["changes"].as_array().map(|a| a.iter().filter_map(|c| c["id"].as_str()).collect())
            .unwrap_or_default();
        if !ids.contains(&"hook-1") || !ids.contains(&"setting-1") {
            return Err(format!("the preview's changes: {:?}", ids));
        }
        let r = sc
            .call("convert.run", json!({"src": old, "out": "", "mod_id": "", "write": true, "skip": ["setting-1"]}),
                  project::LONG_IDLE)
            .map_err(|e| e.to_string())?;
        let dst = PathBuf::from(r["dst"].as_str().unwrap_or_default());
        let kept = std::fs::read_dir(&dst).map_err(|e| e.to_string())?
            .filter_map(|e| e.ok())
            .filter(|e| e.path().extension().is_some_and(|x| x == "rpy"))
            .any(|e| std::fs::read_to_string(e.path()).unwrap_or_default().contains("SELF_COST = 5"));
        if r["converted"] == 1 && r["settings"] == 0 && kept && dst.join("selfold_00_kit.rpy").is_file() {
            Ok(())
        } else {
            Err(format!("{} hook(s), {} setting(s), the skipped line kept: {}", r["converted"], r["settings"], kept))
        }
    });
    step(&mut lines, "convert", convert);

    // the Rigs section: a new rig made, opened, saved unchanged, with no kit mistakes
    let made = studio_core::rig::new(&mut sc, &[], &root.join("SelfRig"), &json!({"game": "images/x.png"}), &json!([640, 480]))
        .map_err(|e| e.message)
        .and_then(|o| {
            let errors = studio_core::rig::save(&mut sc, &[], &root.join("SelfRig"), &o["model"], &json!(null))
                .map_err(|e| e.message)?;
            if errors.is_empty() { Ok(()) } else { Err(errors.join("; ")) }
        });
    step(&mut lines, "rig", made);

    // its preview: the kit's own rig reads the new rig (no mistakes), and the kit's skin shader comes back
    let previewed = studio_core::rig::open(&mut sc, &root.join("SelfRig"))
        .and_then(|o| studio_core::rig::preview(&mut sc, &root.join("SelfRig"), &o["model"]))
        .map_err(|e| e.message)
        .and_then(|p| {
            if p["errors"] != json!([]) {
                Err(p["errors"].to_string())
            } else if p["shaders"]["1"]["code"].as_str().is_some_and(|c| c.contains("gl_Position")) {
                Ok(())
            } else {
                Err("no skin shader came back".to_string())
            }
        });
    step(&mut lines, "preview", previewed);

    // its motion: a push given to the new rig's root through the generators, saved, baked into its keys, given back
    let moved = studio_core::rig::open(&mut sc, &root.join("SelfRig"))
        .map_err(|e| e.message)
        .and_then(|o| {
            let mut m = o["model"].clone();
            let still = &mut m["motion"]["animations"][0];
            still["made"] = json!("generators");
            still["length"] = json!(0.8);
            still["per_stroke"] = json!(16);
            still["generators"] = json!({"root": {"x": [{"kind": "push", "amount": 5, "lag": 0}]}});
            let errors = studio_core::rig::save(&mut sc, &[], &root.join("SelfRig"), &m, &json!(null))
                .map_err(|e| e.message)?;
            if !errors.is_empty() {
                return Err(errors.join("; "));
            }
            let again = studio_core::rig::open(&mut sc, &root.join("SelfRig")).map_err(|e| e.message)?;
            let a = &again["model"]["motion"]["animations"][0];
            if a["made"] == "generators" && a["keys"]["root"]["translate"][8]["x"] == json!(5.0) {
                Ok(())
            } else {
                Err(format!("the push came back as {}", a))
            }
        });
    step(&mut lines, "motion", moved);

    drop(sc);
    let _ = fs::remove_dir_all(&root);
    let text = lines.join("\n") + "\n";
    print!("{}", text);
    let _ = fs::write(std::env::temp_dir().join("scmk_studio_selftest.txt"), &text);
    if lines.iter().all(|l| l.ends_with(": ok")) {
        0
    } else {
        1
    }
}
