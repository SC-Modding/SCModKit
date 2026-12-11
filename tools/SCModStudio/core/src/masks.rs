//! A rig's masks as pictures: one colour, and an alpha the window worked out (a polygon, or a picture's alpha): every
//! pixel is the one colour given, so no picture's colours (a game's) can reach a mask. The one other picture the Studio
//! writes is a cut part's fill (rigs stage 2, `png_rgba`): only into a rig folder's `fill\`, the modder's working file,
//! which ships only packed in the mod's .rpa.
use std::io::Write;

use flate2::write::ZlibEncoder;
use flate2::Compression;

fn crc_table() -> [u32; 256] {
    let mut t = [0u32; 256];
    for (n, e) in t.iter_mut().enumerate() {
        let mut c = n as u32;
        for _ in 0..8 {
            c = if c & 1 != 0 { 0xedb8_8320 ^ (c >> 1) } else { c >> 1 };
        }
        *e = c;
    }
    t
}

fn chunk(out: &mut Vec<u8>, kind: &[u8; 4], body: &[u8], table: &[u32; 256]) {
    out.extend_from_slice(&(body.len() as u32).to_be_bytes());
    let start = out.len();
    out.extend_from_slice(kind);
    out.extend_from_slice(body);
    let mut c = 0xffff_ffffu32;
    for &b in &out[start..] {
        c = table[((c ^ b as u32) & 0xff) as usize] ^ (c >> 8);
    }
    out.extend_from_slice(&(c ^ 0xffff_ffff).to_be_bytes());
}

/// A w x h RGBA PNG (8 bits), every pixel `rgb`, its alpha `alpha` (w * h bytes, rows down).
pub fn png(w: u32, h: u32, rgb: [u8; 3], alpha: &[u8]) -> Vec<u8> {
    assert_eq!(alpha.len(), (w as usize) * (h as usize), "the alpha is w * h bytes");
    let mut raw = Vec::with_capacity((w as usize * 4 + 1) * h as usize);
    for row in alpha.chunks(w as usize) {
        raw.push(0); // no filter
        for &a in row {
            raw.extend_from_slice(&[rgb[0], rgb[1], rgb[2], a]);
        }
    }
    encode(w, h, &raw)
}

/// A w x h RGBA PNG (8 bits) of these pixels (`rgba`: w * h * 4 bytes, rows down): a cut part's fill (stage 2).
pub fn png_rgba(w: u32, h: u32, rgba: &[u8]) -> Vec<u8> {
    assert_eq!(rgba.len(), (w as usize) * (h as usize) * 4, "the pixels are w * h * 4 bytes");
    let mut raw = Vec::with_capacity((w as usize * 4 + 1) * h as usize);
    if w > 0 {
        for row in rgba.chunks(w as usize * 4) {
            raw.push(0); // no filter
            raw.extend_from_slice(row);
        }
    }
    encode(w, h, &raw)
}

/// A PNG's width and height from its header; None for anything that isn't one.
pub fn png_size(bytes: &[u8]) -> Option<(u32, u32)> {
    if bytes.len() < 24 || &bytes[..8] != b"\x89PNG\r\n\x1a\n" || &bytes[12..16] != b"IHDR" {
        return None;
    }
    let w = u32::from_be_bytes(bytes[16..20].try_into().ok()?);
    let h = u32::from_be_bytes(bytes[20..24].try_into().ok()?);
    Some((w, h))
}

fn encode(w: u32, h: u32, raw: &[u8]) -> Vec<u8> {
    let mut z = ZlibEncoder::new(Vec::new(), Compression::best());
    z.write_all(raw).expect("compress in memory");
    let data = z.finish().expect("compress in memory");
    let table = crc_table();
    let mut out = b"\x89PNG\r\n\x1a\n".to_vec();
    let mut ihdr = Vec::new();
    ihdr.extend_from_slice(&w.to_be_bytes());
    ihdr.extend_from_slice(&h.to_be_bytes());
    ihdr.extend_from_slice(&[8, 6, 0, 0, 0]); // 8 bits, RGBA, deflate, no filter set, not interlaced
    chunk(&mut out, b"IHDR", &ihdr, &table);
    chunk(&mut out, b"IDAT", &data, &table);
    chunk(&mut out, b"IEND", &[], &table);
    out
}

/// Standard base64 (with = padding) to bytes; None for anything else.
pub fn from_base64(s: &str) -> Option<Vec<u8>> {
    let s = s.trim_end_matches('=');
    let mut out = Vec::with_capacity(s.len() * 3 / 4);
    let (mut acc, mut bits) = (0u32, 0u32);
    for c in s.bytes() {
        let v = match c {
            b'A'..=b'Z' => c - b'A',
            b'a'..=b'z' => c - b'a' + 26,
            b'0'..=b'9' => c - b'0' + 52,
            b'+' => 62,
            b'/' => 63,
            _ => return None,
        } as u32;
        acc = acc << 6 | v;
        bits += 6;
        if bits >= 8 {
            bits -= 8;
            out.push((acc >> bits & 0xff) as u8);
        }
    }
    Some(out)
}
