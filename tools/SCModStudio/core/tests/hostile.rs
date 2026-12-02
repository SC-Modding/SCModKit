//! Hostile archives: an error, never a panic, a stack overflow or memory without bound.
use std::fs;
use std::io::Write;

use flate2::write::ZlibEncoder;
use flate2::Compression;
use studio_core::pickle;
use studio_core::rpa::{self, Entry, RpaError};

#[test]
fn a_huge_length_is_an_error_not_a_panic() {
    let mut data = vec![0x8e];
    data.extend_from_slice(&[0xff; 8]);
    assert!(pickle::loads(&data).is_err());
}

#[test]
fn deep_nesting_is_refused() {
    let mut data = vec![b']'; 200];
    data.extend(std::iter::repeat_n(b'a', 199));
    data.push(b'.');
    assert!(pickle::loads(&data).unwrap_err().contains("deep"));
}

#[test]
fn a_memo_bomb_is_refused() {
    // a list of two copies of the list before it, 23 times: 2^23 values from a few hundred bytes
    let mut data = vec![0x80, 2, b']', b'q', 0];
    for i in 0..23u8 {
        data.extend_from_slice(&[b'(', b'h', i, b'h', i, b'l', b'q', i + 1]);
    }
    data.push(b'.');
    assert!(pickle::loads(&data).unwrap_err().contains("too large"));
}

#[test]
fn a_zlib_bomb_is_refused() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("bomb.rpa");
    let mut z = ZlibEncoder::new(Vec::new(), Compression::fast());
    z.write_all(&vec![0u8; 80 << 20]).unwrap();
    let body = z.finish().unwrap();
    let mut data = format!("RPA-3.0 {:016x} {:08x}\n", 34, 0x42).into_bytes();
    data.extend_from_slice(&body);
    fs::write(&path, data).unwrap();
    match rpa::index(&path) {
        Err(RpaError::BadIndex(why)) => assert!(why.contains("too large"), "{}", why),
        other => panic!("{:?}", other),
    }
}

#[test]
fn a_length_past_the_end_is_an_error() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("small.rpa");
    fs::write(&path, b"RPA-3.0 0000000000000000 00000000\nabc").unwrap();
    let e = Entry { offset: 34, length: 1 << 62, prefix: Vec::new() };
    assert!(rpa::read(&path, &e).is_err());
}
