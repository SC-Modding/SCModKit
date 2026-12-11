//! Masks: one colour and an alpha, written as a PNG by the core (the only picture it writes), never inside a game
//! folder, only into a rig folder at the rig's size. The PNG is read back by Python's own zlib, not by this code.
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

use serde_json::{json, Value};
use studio_core::masks;
use studio_core::profiles::{self, Profile};
use studio_core::rig;

fn a_game(root: &Path) -> Profile {
    let g = root.join("Game");
    fs::create_dir_all(g.join("game").join("images")).unwrap();
    fs::create_dir_all(g.join("renpy")).unwrap();
    fs::write(g.join("Game.exe"), b"").unwrap();
    profiles::detect(&g).unwrap()
}

fn a_rig(root: &Path, w: u32, h: u32) -> PathBuf {
    let f = root.join("MyRig");
    fs::create_dir_all(&f).unwrap();
    fs::write(f.join("skeleton.json"), r#"{"bones": [{"name": "root"}], "animations": {}}"#).unwrap();
    fs::write(f.join("skin.json"), format!(r#"{{"size": [{}, {}], "skin": {{"root": [1, 1, 5]}}}}"#, w, h)).unwrap();
    f
}

fn read_png(path: &Path) -> Value {
    // a PNG read with Python's zlib: its size, the colours its pixels have, and its alpha bytes
    let code = r#"
import json, struct, sys, zlib
d = open(sys.argv[1], "rb").read()
assert d[:8] == b"\x89PNG\r\n\x1a\n"
i, idat, ihdr = 8, b"", None
while i < len(d):
    n, kind = struct.unpack(">I4s", d[i:i + 8])
    body = d[i + 8:i + 8 + n]
    assert zlib.crc32(kind + body) & 0xffffffff == struct.unpack(">I", d[i + 8 + n:i + 12 + n])[0], kind
    if kind == b"IHDR":
        ihdr = struct.unpack(">IIBBBBB", body)
    elif kind == b"IDAT":
        idat += body
    i += 12 + n
w, h, depth, ctype = ihdr[:4]
raw = zlib.decompress(idat)
colours, alpha = set(), []
for y in range(h):
    row = raw[y * (w * 4 + 1):(y + 1) * (w * 4 + 1)]
    assert row[0] == 0
    for x in range(w):
        r, g, b, a = row[1 + x * 4:5 + x * 4]
        colours.add((r, g, b))
        alpha.append(a)
print(json.dumps({"w": w, "h": h, "depth": depth, "type": ctype, "colours": sorted(colours), "alpha": alpha}))
"#;
    let out = Command::new("python").args(["-I", "-c", code]).arg(path).output().unwrap();
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    serde_json::from_slice(&out.stdout).unwrap()
}

fn b64(bytes: &[u8]) -> String {
    const T: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut s = String::new();
    for c in bytes.chunks(3) {
        let n = (c[0] as u32) << 16 | (*c.get(1).unwrap_or(&0) as u32) << 8 | *c.get(2).unwrap_or(&0) as u32;
        for i in 0..4 {
            s.push(if i <= c.len() { T[(n >> (18 - 6 * i) & 63) as usize] as char } else { '=' });
        }
    }
    s
}

#[test]
fn png_has_one_colour() {
    let dir = tempfile::tempdir().unwrap();
    let alpha: Vec<u8> = (0..12).map(|i| (i * 20) as u8).collect();
    let p = dir.path().join("m.png");
    fs::write(&p, masks::png(4, 3, [46, 12, 12], &alpha)).unwrap();
    let r = read_png(&p);
    assert_eq!((r["w"].as_u64(), r["h"].as_u64(), r["depth"].as_u64(), r["type"].as_u64()), (Some(4), Some(3), Some(8), Some(6)));
    assert_eq!(r["colours"], json!([[46, 12, 12]]));
    assert_eq!(r["alpha"], json!(alpha));
}

#[test]
fn mask_write_writes_one_mask_in_the_rig_folder() {
    let dir = tempfile::tempdir().unwrap();
    let folder = a_rig(dir.path(), 5, 2);
    let alpha = [0u8, 255, 128, 7, 9, 255, 0, 1, 2, 3];
    rig::mask_write(&[], &folder, "fold_mask.png", 5, 2, [255, 255, 255], &b64(&alpha)).unwrap();
    let r = read_png(&folder.join("fold_mask.png"));
    assert_eq!(r["colours"], json!([[255, 255, 255]]));
    assert_eq!(r["alpha"], json!(alpha));
}

#[test]
fn mask_write_refusals() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    let ps = vec![g.clone()];
    let folder = a_rig(dir.path(), 5, 2);
    let in_game = a_rig(&g.folder.join("game"), 5, 2);
    let ok = b64(&[1u8; 10]);
    let cases: Vec<(PathBuf, &str, u32, u32, String)> = vec![
        (in_game.clone(), "m.png", 5, 2, ok.clone()),           // inside a game
        (folder.clone(), "../m.png", 5, 2, ok.clone()),         // a name that isn't a file in the rig folder
        (folder.clone(), "Mask.PNG", 5, 2, ok.clone()),
        (folder.clone(), "m.webp", 5, 2, ok.clone()),
        (folder.clone(), "m.png", 6, 2, b64(&[1u8; 12])),      // not the skin's size
        (folder.clone(), "m.png", 5, 2, b64(&[1u8; 9])),       // the alpha's length
        (folder.clone(), "m.png", 5, 2, "not base64!".to_string()),
        (dir.path().join("NoRig"), "m.png", 5, 2, ok.clone()), // not a rig folder
    ];
    for (f, name, w, h, a) in cases {
        assert!(rig::mask_write(&ps, &f, name, w, h, [1, 2, 3], &a).is_err(), "{} {}", f.display(), name);
    }
    assert!(!folder.join("m.png").exists() && !in_game.join("m.png").exists() && !dir.path().join("m.png").exists());
}

#[test]
fn mask_write_never_writes_over_the_rig_s_picture() {
    // the rig's own picture (studio.json's file) is the modder's art: a mask of that name, in any case, is refused
    let dir = tempfile::tempdir().unwrap();
    let folder = a_rig(dir.path(), 2, 1);
    fs::write(folder.join("studio.json"), r#"{"format": 1, "picture": {"file": "Body.PNG"}}"#).unwrap();
    fs::write(folder.join("Body.PNG"), b"the modder's art").unwrap();
    let e = rig::mask_write(&[], &folder, "body.png", 2, 1, [1, 2, 3], &b64(&[9, 9])).unwrap_err();
    assert!(e.message.contains("the rig's picture"), "{}", e.message);
    assert_eq!(fs::read(folder.join("Body.PNG")).unwrap(), b"the modder's art");
}

// ---- paintings (1.3 C): paint/<bone>.png, one colour (white), a quarter of the rig's size rounded up ----------------
#[test]
fn paint_write_writes_a_quarter_size_painting() {
    let dir = tempfile::tempdir().unwrap();
    let folder = a_rig(dir.path(), 1366, 768);                     // a quarter: 342 x 192 (Review Focus 5)
    let alpha: Vec<u8> = (0..342 * 192).map(|i| (i % 251) as u8).collect();
    rig::paint_write(&[], &folder, "arm_l", 342, 192, &b64(&alpha)).unwrap();
    let r = read_png(&folder.join("paint").join("arm_l.png"));
    assert_eq!((r["w"].as_u64(), r["h"].as_u64()), (Some(342), Some(192)));
    assert_eq!(r["colours"], json!([[255, 255, 255]]));
    assert_eq!(r["alpha"], json!(alpha));
    rig::paint_remove(&[], &folder, "arm_l").unwrap();
    assert!(!folder.join("paint").join("arm_l.png").exists());
    rig::paint_remove(&[], &folder, "arm_l").unwrap();             // nothing there: fine
}

#[test]
fn paint_write_refusals() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    let ps = vec![g.clone()];
    let folder = a_rig(dir.path(), 1366, 768);
    let in_game = a_rig(&g.folder.join("game"), 1366, 768);
    let ok = b64(&vec![1u8; 342 * 192]);
    let cases: Vec<(PathBuf, &str, u32, u32, String)> = vec![
        (in_game.clone(), "arm", 342, 192, ok.clone()),                     // inside a game
        (folder.clone(), "../arm", 342, 192, ok.clone()),                   // not a bone's name
        (folder.clone(), "Arm", 342, 192, ok.clone()),
        (folder.clone(), "1arm", 342, 192, ok.clone()),
        (folder.clone(), "arm", 341, 192, b64(&vec![1u8; 341 * 192])),     // not a quarter of the skin's size
        (folder.clone(), "arm", 342, 192, b64(&vec![1u8; 100])),           // the alpha's length
        (dir.path().join("NoRig"), "arm", 342, 192, ok.clone()),           // not a rig folder
    ];
    for (f, bone, w, h, a) in cases {
        assert!(rig::paint_write(&ps, &f, bone, w, h, &a).is_err(), "{} {} {}x{}", f.display(), bone, w, h);
    }
    assert!(!folder.join("paint").exists() && !in_game.join("paint").exists());
    assert!(rig::paint_remove(&ps, &in_game, "arm").is_err());
}

// ---- maps.json (1.3 D): the paintings at the grids' points, written by the window's save -----------------------
#[test]
fn maps_write_writes_and_removes_maps_json() {
    let dir = tempfile::tempdir().unwrap();
    let folder = a_rig(dir.path(), 1366, 768);
    let text = "{\"format\": 1, \"size\": [1366, 768], \"grids\": {}}\n";
    rig::maps_write(&[], &folder, text).unwrap();
    assert_eq!(fs::read_to_string(folder.join("maps.json")).unwrap(), text);
    rig::maps_remove(&[], &folder).unwrap();
    assert!(!folder.join("maps.json").exists());
    rig::maps_remove(&[], &folder).unwrap();                       // nothing there: fine
}

#[test]
fn maps_write_refusals() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    let ps = vec![g.clone()];
    let folder = a_rig(dir.path(), 1366, 768);
    let in_game = a_rig(&g.folder.join("game"), 1366, 768);
    let ok = "{\"format\": 1, \"size\": [1366, 768], \"grids\": {}}";
    let cases: Vec<(PathBuf, &str)> = vec![
        (in_game.clone(), ok),                                                  // inside a game
        (dir.path().join("NoRig"), ok),                                         // not a rig folder
        (folder.clone(), "not json"),
        (folder.clone(), "{\"format\": 2, \"size\": [1366, 768], \"grids\": {}}"),
        (folder.clone(), "{\"format\": 1, \"size\": [1920, 1080], \"grids\": {}}"),   // not the skin's size
    ];
    for (f, text) in cases {
        assert!(rig::maps_write(&ps, &f, text).is_err(), "{} {}", f.display(), text);
    }
    assert!(!folder.join("maps.json").exists() && !in_game.join("maps.json").exists());
    assert!(rig::maps_remove(&ps, &in_game).is_err());
}

// ---- mesh.json (the mesh step): the mesh that follows the painting, written by the window's save, as maps.json ---
#[test]
fn mesh_write_writes_and_removes_mesh_json() {
    let dir = tempfile::tempdir().unwrap();
    let folder = a_rig(dir.path(), 1366, 768);
    let text = "{\"format\": 1, \"size\": [1366, 768], \"tiers\": {}}\n";
    rig::mesh_write(&[], &folder, text).unwrap();
    assert_eq!(fs::read_to_string(folder.join("mesh.json")).unwrap(), text);
    rig::mesh_remove(&[], &folder).unwrap();
    assert!(!folder.join("mesh.json").exists());
    rig::mesh_remove(&[], &folder).unwrap();                       // nothing there: fine
}

#[test]
fn mesh_write_refusals() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    let ps = vec![g.clone()];
    let folder = a_rig(dir.path(), 1366, 768);
    let in_game = a_rig(&g.folder.join("game"), 1366, 768);
    let ok = "{\"format\": 1, \"size\": [1366, 768], \"tiers\": {}}";
    let cases: Vec<(PathBuf, &str)> = vec![
        (in_game.clone(), ok),
        (dir.path().join("NoRig"), ok),
        (folder.clone(), "not json"),
        (folder.clone(), "{\"format\": 2, \"size\": [1366, 768], \"tiers\": {}}"),
        (folder.clone(), "{\"format\": 1, \"size\": [1920, 1080], \"tiers\": {}}"),
    ];
    for (f, text) in cases {
        assert!(rig::mesh_write(&ps, &f, text).is_err(), "{} {}", f.display(), text);
    }
    assert!(!folder.join("mesh.json").exists() && !in_game.join("mesh.json").exists());
    assert!(rig::mesh_remove(&ps, &in_game).is_err());
}
