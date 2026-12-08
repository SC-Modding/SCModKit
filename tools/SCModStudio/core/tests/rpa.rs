//! Reading the game's .rpa archives: in memory, never writing, never running a pickle.
use std::fs;
use std::io::Write;
use std::path::PathBuf;

use flate2::write::ZlibEncoder;
use flate2::Compression;
use studio_core::rpa::{self, RpaError};

/// A test archive by its name; on disk it ends in ".fixture" (kit 1.1.0): the game reads every .rpa under its folders
/// at boot, and the modder download carries this repo, so a broken test archive there stopped a game it was unzipped
/// into.
fn fixture(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests").join("fixtures").join(format!("{}.fixture", name))
}

#[test]
fn index_reads_rpa3() {
    // small.rpa was made by the kit's own tools/scmk_pack.py build_rpa (a pickle of protocol 2, a key)
    let idx = rpa::index(&fixture("small.rpa")).unwrap();
    let mut names: Vec<&String> = idx.keys().collect();
    names.sort();
    assert_eq!(names, ["a.txt", "b/c.txt", "images/x.png"]);
}

#[test]
fn read_gives_the_bytes() {
    let path = fixture("small.rpa");
    let idx = rpa::index(&path).unwrap();
    assert_eq!(rpa::read(&path, &idx["a.txt"]).unwrap(), b"hello");
    assert_eq!(rpa::read(&path, &idx["b/c.txt"]).unwrap(), "Святая".as_bytes());
    assert_eq!(rpa::read(&path, &idx["images/x.png"]).unwrap(), (0u8..=255).collect::<Vec<u8>>());
}

#[test]
fn refuses_rpa2() {
    assert!(matches!(rpa::index(&fixture("rpa2.rpa")), Err(RpaError::NotRpa3)));
}

#[test]
fn refuses_a_pickle_with_other_types() {
    // a hostile index: a GLOBAL (the only way a pickle runs code) is refused, never looked up
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("evil.rpa");
    let pickle = b"\x80\x02cos\nsystem\nq\x00X\x04\x00\x00\x00echoq\x01\x85q\x02Rq\x03.";
    let mut z = ZlibEncoder::new(Vec::new(), Compression::default());
    z.write_all(pickle).unwrap();
    let body = z.finish().unwrap();
    let mut data = format!("RPA-3.0 {:016x} {:08x}\n", 34, 0x42).into_bytes();
    data.extend_from_slice(&body);
    fs::write(&path, data).unwrap();
    assert!(matches!(rpa::index(&path), Err(RpaError::BadIndex(_))));
}

#[test]
fn a_cut_archive_is_an_error_not_a_panic() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("cut.rpa");
    let whole = fs::read(fixture("small.rpa")).unwrap();
    fs::write(&path, &whole[..whole.len() - 20]).unwrap();
    assert!(rpa::index(&path).is_err());
}

#[test]
fn reading_changes_nothing() {
    let path = fixture("small.rpa");
    let before = (fs::read(&path).unwrap(), fs::metadata(&path).unwrap().modified().unwrap());
    let idx = rpa::index(&path).unwrap();
    for e in idx.values() {
        rpa::read(&path, e).unwrap();
    }
    let after = (fs::read(&path).unwrap(), fs::metadata(&path).unwrap().modified().unwrap());
    assert_eq!(before, after);
}
