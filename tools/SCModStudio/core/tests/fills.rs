//! Fill pictures (rigs stage 2): fill/<bone>.png in a rig folder, the picture behind a cut part, and the two working
//! files Export the hole writes (fill/<bone>_hole.png, fill/<bone>_start.png). Written only into a rig folder's fill\,
//! never inside a game folder; read back by Python's own zlib, not by this code.
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

use serde_json::Value;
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

fn a_rig(root: &Path) -> PathBuf {
    let f = root.join("MyRig");
    fs::create_dir_all(&f).unwrap();
    fs::write(f.join("skeleton.json"), r#"{"bones": [{"name": "root"}], "animations": {}}"#).unwrap();
    fs::write(f.join("skin.json"), r#"{"size": [400, 200], "skin": {"root": [1, 1, 5]}}"#).unwrap();
    f
}

fn b64(bytes: &[u8]) -> String {
    const A: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::new();
    for c in bytes.chunks(3) {
        let n = (c[0] as u32) << 16 | (*c.get(1).unwrap_or(&0) as u32) << 8 | *c.get(2).unwrap_or(&0) as u32;
        for i in 0..4 {
            out.push(if i <= c.len() { A[(n >> (18 - 6 * i) & 63) as usize] as char } else { '=' });
        }
    }
    out
}

fn read_rgba(path: &Path) -> Value {
    // a PNG read with Python's zlib: its size and its pixels (RGBA, 8 bits, filter 0 rows only)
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
assert (depth, ctype) == (8, 6)
raw = zlib.decompress(idat)
px = []
for y in range(h):
    row = raw[y * (4 * w + 1):(y + 1) * (4 * w + 1)]
    assert row[0] == 0
    px += list(row[1:])
print(json.dumps({"w": w, "h": h, "rgba": px}))
"#;
    let out = Command::new("python").args(["-I", "-c", code]).arg(path).output().unwrap();
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    serde_json::from_slice(&out.stdout).unwrap()
}

#[test]
fn png_rgba_reads_back() {
    let rgba: Vec<u8> = (0..3 * 2 * 4).map(|i| (i * 11) as u8).collect();
    let png = masks::png_rgba(3, 2, &rgba);
    assert_eq!(masks::png_size(&png), Some((3, 2)));
    let dir = tempfile::tempdir().unwrap();
    let p = dir.path().join("x.png");
    fs::write(&p, &png).unwrap();
    let r = read_rgba(&p);
    assert_eq!((r["w"].as_u64(), r["h"].as_u64()), (Some(3), Some(2)));
    assert_eq!(r["rgba"], serde_json::json!(rgba));
    assert_eq!(masks::png_size(b"not a png at all, not at all"), None);
    assert_eq!(masks::png_size(b"\x89PNG"), None);
}

#[test]
fn fill_write_writes_fill_hole_and_start() {
    let dir = tempfile::tempdir().unwrap();
    let folder = a_rig(dir.path());
    let rgba: Vec<u8> = (0..5 * 4 * 4).map(|i| (i * 3) as u8).collect();
    for name in ["bone3.png", "bone3_hole.png", "bone3_start.png"] {
        rig::fill_write(&[], &folder, name, 5, 4, &b64(&rgba)).unwrap();
        let r = read_rgba(&folder.join("fill").join(name));
        assert_eq!(r["rgba"], serde_json::json!(rgba), "{}", name);
    }
    let left: Vec<_> = fs::read_dir(folder.join("fill")).unwrap().map(|e| e.unwrap().file_name()).collect();
    assert_eq!(left.len(), 3, "no file written aside is left: {:?}", left);
}

#[test]
fn fill_write_takes_a_pictures_folder() {
    // (1.4.5) fills by picture: fill\<picture>\<bone>.png, and its working files beside it
    let dir = tempfile::tempdir().unwrap();
    let folder = a_rig(dir.path());
    let rgba = [9u8; 2 * 2 * 4];
    for name in ["legs_1/bone3.png", "legs_1/bone3_hole.png", "body/bone3_start.png"] {
        rig::fill_write(&[], &folder, name, 2, 2, &b64(&rgba)).unwrap();
        assert!(folder.join("fill").join(name).is_file(), "{}", name);
    }
    let left: Vec<_> = fs::read_dir(folder.join("fill").join("legs_1")).unwrap().map(|e| e.unwrap().file_name()).collect();
    assert_eq!(left.len(), 2, "no file written aside is left: {:?}", left);
    for bad in ["legs_1/../x.png", "Legs/x.png", "a/b/c.png", "/x.png", "legs_1/", "legs-1/x.png", "legs_1\\x.png"] {
        assert!(rig::fill_write(&[], &folder, bad, 2, 2, &b64(&rgba)).is_err(), "{}", bad);
    }
    let mine = dir.path().join("painted.png");
    fs::write(&mine, masks::png_rgba(2, 2, &rgba)).unwrap();
    rig::fill_use(&[], &folder, "bone3", "legs_2/bone3.png", &mine, [0, 0, 2, 2]).unwrap();
    assert!(folder.join("fill").join("legs_2").join("bone3.png").is_file());
}

#[test]
fn fill_write_takes_art_and_shapes() {
    // (1.4.5 part 2) a piece's art, art\<picture>\<piece>.png, and its shape, piece\<piece>.png, beside the skin
    let dir = tempfile::tempdir().unwrap();
    let folder = a_rig(dir.path());
    let rgba = [7u8; 2 * 2 * 4];
    for (name, at) in [("art/hero_0/arm.png", folder.join("art").join("hero_0").join("arm.png")),
                       ("piece/torso.png", folder.join("piece").join("torso.png"))] {
        rig::fill_write(&[], &folder, name, 2, 2, &b64(&rgba)).unwrap();
        assert!(at.is_file(), "{}", name);
    }
    assert!(!folder.join("fill").join("art").exists());
    for bad in ["art/x.png", "art/a/b/c.png", "piece/a/b.png", "art/Hero/arm.png", "piece/../x.png", "art/hero_0/arm.psd"] {
        assert!(rig::fill_write(&[], &folder, bad, 2, 2, &b64(&rgba)).is_err(), "{}", bad);
    }
}

#[test]
fn art_goes_into_the_rpa() {
    // (1.4.5 part 2) the pieces' art (the modder's drawing over the game's art) goes in the fills archive with the
    // fills; shapes (one-colour masks) don't: they ship with the rig like paintings
    let dir = tempfile::tempdir().unwrap();
    let m = dir.path().join("MyMod");
    let rig = m.join("rigs").join("hero");
    for d in ["art/hero_0", "piece", "fill/hero_0"] {
        fs::create_dir_all(rig.join(d)).unwrap();
    }
    fs::write(rig.join("skeleton.json"), "{}").unwrap();
    fs::write(rig.join("skin.json"), r#"{"cuts": {"pieces": [
              {"name": "arm", "bone": "bone3", "art": {"images/x/hero_0.png": {"file": "art/hero_0/arm.png", "at": [1, 2]}}},
              {"name": "torso", "shape": "piece/torso.png", "art": {"images/x/legs.png": {"file": "../../../out.png", "at": [0, 0]}}}],
              "fills": {"images/x/hero_0.png": {"arm": {"fill": "fill/hero_0/arm.png", "at": [1, 2]}}}}}"#).unwrap();
    for (n, b) in [("art/hero_0/arm.png", &b"art"[..]), ("art/hero_0/old.png", b"left over"), ("piece/torso.png", b"mask"),
                   ("fill/hero_0/arm.png", b"fill")] {
        fs::write(rig.join(n), b).unwrap();
    }
    let path = fills::fills_archive(&m, "MyMod").unwrap().unwrap();
    let idx = rpa::index(&path).unwrap();
    let mut names: Vec<String> = idx.keys().cloned().collect();
    names.sort();
    assert_eq!(names, vec!["rigs/hero/art/hero_0/arm.png".to_string(), "rigs/hero/fill/hero_0/arm.png".to_string()]);
    assert_eq!(rpa::read(&path, &idx["rigs/hero/art/hero_0/arm.png"]).unwrap(), b"art");
}

#[test]
fn psd_never_packed() {
    // (1.4.5 part 2) a PSD is a working file: even named by a cut (by mistake), it never goes in
    let dir = tempfile::tempdir().unwrap();
    let m = dir.path().join("MyMod");
    let rig = m.join("rigs").join("hero");
    fs::create_dir_all(rig.join("art").join("hero_0")).unwrap();
    fs::write(rig.join("skeleton.json"), "{}").unwrap();
    fs::write(rig.join("skin.json"), r#"{"cuts": {"pieces": [
              {"name": "arm", "bone": "bone3", "art": {"images/x/hero_0.png": {"file": "arm_over_body.psd", "at": [1, 2]}}}],
              "fills": {"images/x/hero_0.png": {"arm": {"fill": "art/hero_0/arm.PSD", "at": [1, 2]}}}}}"#).unwrap();
    fs::write(rig.join("arm_over_body.psd"), b"8BPS").unwrap();
    fs::write(rig.join("art").join("hero_0").join("arm.PSD"), b"8BPS").unwrap();
    assert_eq!(fills::fills_archive(&m, "MyMod").unwrap(), None);
}

#[test]
fn fill_write_refuses_bad_names_and_game_folders() {
    let dir = tempfile::tempdir().unwrap();
    let g = a_game(dir.path());
    let ps = vec![g.clone()];
    let folder = a_rig(dir.path());
    let in_game = a_rig(&g.folder.join("game"));
    let ok = b64(&[1u8; 2 * 2 * 4]);
    let cases: Vec<(PathBuf, &str, u32, u32, String)> = vec![
        (in_game.clone(), "arm.png", 2, 2, ok.clone()),                     // inside a game
        (folder.clone(), "../arm.png", 2, 2, ok.clone()),                   // not a name of fill\
        (folder.clone(), "Arm.png", 2, 2, ok.clone()),
        (folder.clone(), "arm.webp", 2, 2, ok.clone()),
        (folder.clone(), "arm", 2, 2, ok.clone()),
        (folder.clone(), "arm.png", 2, 2, b64(&[1u8; 5])),                  // the pixels' length
        (folder.clone(), "arm.png", 0, 2, b64(&[])),                        // no picture
        (dir.path().join("NoRig"), "arm.png", 2, 2, ok.clone()),            // not a rig folder
    ];
    for (f, name, w, h, a) in cases {
        assert!(rig::fill_write(&ps, &f, name, w, h, &a).is_err(), "{} {} {}x{}", f.display(), name, w, h);
    }
    assert!(!folder.join("fill").exists() && !in_game.join("fill").exists());
}

#[test]
fn fill_use_checks_the_size() {
    let dir = tempfile::tempdir().unwrap();
    let folder = a_rig(dir.path());
    let mine = dir.path().join("painted.png");
    fs::write(&mine, masks::png_rgba(4, 3, &[7u8; 4 * 3 * 4])).unwrap();
    rig::fill_use(&[], &folder, "bone3", "bone3_2.png", &mine, [10, 20, 14, 23]).unwrap();
    assert_eq!(fs::read(folder.join("fill").join("bone3_2.png")).unwrap(), fs::read(&mine).unwrap());
    let e = rig::fill_use(&[], &folder, "bone3", "bone3.png", &mine, [10, 20, 15, 23]).unwrap_err();
    assert_eq!(e.message, "That picture is 4 x 3; the hole's box is 5 x 3: paint over bone3_start.png and save it \
                           at the same size.");
    let text = dir.path().join("notes.png");
    fs::write(&text, b"just words").unwrap();
    let e = rig::fill_use(&[], &folder, "bone3", "bone3.png", &text, [10, 20, 14, 23]).unwrap_err();
    assert!(e.message.contains("isn't a PNG picture"), "{}", e.message);
    assert!(rig::fill_use(&[], &folder, "Bone", "bone.png", &mine, [10, 20, 14, 23]).is_err());
    assert!(rig::fill_use(&[], &folder, "bone3", "../x.png", &mine, [10, 20, 14, 23]).is_err());
}

// ---- the fills archive (stage 2): fill pictures go out only packed, in <mod id>_fills.rpa ------------------------
use studio_core::fills;
use studio_core::rpa;

#[test]
fn rpa_write_reads_back() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("x.rpa");
    let files = vec![("a.txt".to_string(), b"hello".to_vec()), ("rigs/hero/fill/bone3.png".to_string(), (0u8..=255).collect()),
                     ("b/Святая.txt".to_string(), vec![])];
    rpa::write(&path, &files).unwrap();
    let idx = rpa::index(&path).unwrap();
    assert_eq!(idx.len(), 3);
    for (name, bytes) in &files {
        assert_eq!(&rpa::read(&path, &idx[name]).unwrap(), bytes, "{}", name);
    }
    let left: Vec<_> = fs::read_dir(dir.path()).unwrap().map(|e| e.unwrap().file_name()).collect();
    assert_eq!(left.len(), 1, "no file written aside is left: {:?}", left);
}

#[test]
fn python_reads_our_rpa() {
    // the kit's own reader (tools/scmk_pack.py, as Ren'Py reads an RPA-3.0: a zlib'd pickle of protocol 2)
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("x.rpa");
    rpa::write(&path, &[("fill/a.png".to_string(), b"one".to_vec()), ("fill/b.png".to_string(), vec![7u8; 70000])]).unwrap();
    let tools = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("..");
    let code = "import json, sys; sys.path.insert(0, sys.argv[1]); import scmk_pack; \
                d = scmk_pack.read_rpa(sys.argv[2]); print(json.dumps({k: [len(v), v[:3].hex()] for k, v in sorted(d.items())}))";
    let out = Command::new("python").args(["-I", "-c", code]).arg(&tools).arg(&path).output().unwrap();
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    let v: Value = serde_json::from_slice(&out.stdout).unwrap();
    assert_eq!(v, serde_json::json!({"fill/a.png": [3, "6f6e65"], "fill/b.png": [70000, "070707"]}));
}

fn a_mod(root: &Path) -> PathBuf {
    let m = root.join("MyMod");
    let rig = m.join("rigs").join("hero");
    fs::create_dir_all(rig.join("fill")).unwrap();
    fs::write(rig.join("skeleton.json"), "{}").unwrap();
    // only the fills a cut names go in: old.png (a fill left over, Built-in chosen again) stays out
    fs::write(rig.join("skin.json"), r#"{"cuts": {"picture": "p.png", "bones": {"bone3": {"fill": "fill/bone3.png", "at": [1, 2]},
              "arm": {}, "leg": {"fill": "../../MyMod_img.rpa", "at": [0, 0]}}}}"#).unwrap();
    for (n, b) in [("bone3.png", &b"fill"[..]), ("old.png", b"left over"), ("bone3_hole.png", b"hole"), ("bone3_start.png", b"start"), (".bone3.png.writing", b"x")] {
        fs::write(rig.join("fill").join(n), b).unwrap();
    }
    fs::create_dir_all(m.join("img").join("fill")).unwrap();          // a fill folder that isn't a rig's: left alone
    fs::write(m.join("img").join("fill").join("x.png"), b"mine").unwrap();
    fs::write(m.join("MyMod_img.rpa"), b"the modder's own archive").unwrap();
    m
}

#[test]
fn fills_archive_names_and_skips() {
    let dir = tempfile::tempdir().unwrap();
    let m = a_mod(dir.path());
    let path = fills::fills_archive(&m, "MyMod").unwrap().unwrap();
    assert_eq!(path, m.join("MyMod_fills.rpa"));
    let idx = rpa::index(&path).unwrap();
    assert_eq!(idx.keys().cloned().collect::<Vec<_>>(), vec!["rigs/hero/fill/bone3.png".to_string()]);
    assert_eq!(rpa::read(&path, &idx["rigs/hero/fill/bone3.png"]).unwrap(), b"fill");
    assert_eq!(fs::read(m.join("MyMod_img.rpa")).unwrap(), b"the modder's own archive");
    // made new each time: no cut naming a fill any more, then: the archive goes too
    fs::write(m.join("rigs").join("hero").join("skin.json"), r#"{"cuts": {"picture": "p.png", "bones": {"bone3": {}}}}"#).unwrap();
    assert_eq!(fills::fills_archive(&m, "MyMod").unwrap(), None);
    assert!(!m.join("MyMod_fills.rpa").exists());
}

#[test]
fn fills_archive_takes_fills_by_picture() {
    // (1.4.5) "fills": {picture: {bone: {"fill": path}}} named too; their working files and old ones stay out
    let dir = tempfile::tempdir().unwrap();
    let m = dir.path().join("MyMod");
    let rig = m.join("rigs").join("hero");
    fs::create_dir_all(rig.join("fill").join("legs_1")).unwrap();
    fs::write(rig.join("skeleton.json"), "{}").unwrap();
    fs::write(rig.join("skin.json"), r#"{"cuts": {"bones": {"bone3": {}}, "fills": {
              "images/scenes/x/legs_1.png": {"bone3": {"fill": "fill/legs_1/bone3.png", "at": [1, 2]}},
              "images/scenes/x/body.png": {"bone3": {"fill": "../../../out.png", "at": [0, 0]}}}}}"#).unwrap();
    for (n, b) in [("bone3.png", &b"fill"[..]), ("bone3_hole.png", b"hole"), ("old.png", b"left over")] {
        fs::write(rig.join("fill").join("legs_1").join(n), b).unwrap();
    }
    let path = fills::fills_archive(&m, "MyMod").unwrap().unwrap();
    let names: Vec<String> = rpa::index(&path).unwrap().keys().cloned().collect();
    assert_eq!(names, vec!["rigs/hero/fill/legs_1/bone3.png".to_string()]);
}

/// A mod's fills archive written on request (FILLS_MOD=<mod folder>, FILLS_ID=<mod id>), as Make the zip writes it:
/// for the game's own check (tools\SCModKit\check_cuts\cut_check.py). Nothing without the variables.
#[test]
fn writes_a_mods_fills_archive_on_request() {
    if let (Ok(m), Ok(id)) = (std::env::var("FILLS_MOD"), std::env::var("FILLS_ID")) {
        let path = fills::fills_archive(Path::new(&m), &id).unwrap();
        println!("FILLS_ARCHIVE {:?}", path);
    }
}

#[test]
fn fills_archive_stays_inside_the_mod() {
    // (the review's small items) a folder link inside the mod (a junction to a rig elsewhere) isn't followed
    let dir = tempfile::tempdir().unwrap();
    let m = a_mod(dir.path());
    let outside = dir.path().join("Elsewhere");
    let rig = outside.join("rig");
    fs::create_dir_all(rig.join("fill")).unwrap();
    fs::write(rig.join("skeleton.json"), "{}").unwrap();
    fs::write(rig.join("skin.json"), r#"{"cuts": {"picture": "p.png", "bones": {"b": {"fill": "fill/b.png", "at": [0, 0]}}}}"#).unwrap();
    fs::write(rig.join("fill").join("b.png"), b"not this mod's").unwrap();
    let link = m.join("linked");
    let ok = Command::new("cmd").args(["/c", "mklink", "/J"]).arg(&link).arg(&outside).output().unwrap().status.success();
    assert!(ok && link.join("rig").join("skin.json").is_file(), "the junction couldn't be made");
    let path = fills::fills_archive(&m, "MyMod").unwrap().unwrap();
    let names: Vec<String> = rpa::index(&path).unwrap().keys().cloned().collect();
    assert_eq!(names, vec!["rigs/hero/fill/bone3.png".to_string()]);
}
