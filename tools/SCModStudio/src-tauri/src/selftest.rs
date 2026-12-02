//! sc-mod-studio.exe --selftest: checks the Studio without opening a window. Each step prints "<step>: ok" or
//! "<step>: FAILED <why>"; the lines also go to %TEMP%\scmk_studio_selftest.txt. Exit code 0 only when all are ok.
use std::fs;
use std::path::{Path, PathBuf};

use serde_json::json;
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
