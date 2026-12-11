//! The game's .rpa archives (RPA-3.0), read only and in memory: the Studio never writes a game file. It writes one
//! archive of its own (stage 2): a mod's fills, `<mod id>_fills.rpa` in the mod's folder (fills.rs).
use std::collections::HashMap;
use std::fmt;
use std::fs::File;
use std::io::{BufRead, BufReader, Read, Seek, SeekFrom};
use std::path::Path;

use flate2::read::ZlibDecoder;

use crate::pickle::{self, Value};

/// Where a file is in an archive: its offset and length (the key already taken off) and the bytes stored in the
/// index in front of it (usually none).
#[derive(Debug, Clone, PartialEq)]
pub struct Entry {
    pub offset: u64,
    pub length: u64,
    pub prefix: Vec<u8>,
}

#[derive(Debug)]
pub enum RpaError {
    Io(std::io::Error),
    NotRpa3,
    BadIndex(String),
}

impl fmt::Display for RpaError {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        match self {
            RpaError::Io(e) => write!(f, "can't read the archive: {}", e),
            RpaError::NotRpa3 => write!(f, "not an RPA-3.0 archive"),
            RpaError::BadIndex(why) => write!(f, "the archive's index can't be read: {}", why),
        }
    }
}

impl From<std::io::Error> for RpaError {
    fn from(e: std::io::Error) -> Self {
        RpaError::Io(e)
    }
}

fn int(v: &Value) -> Result<i64, RpaError> {
    match v {
        Value::Int(n) => Ok(*n),
        _ => Err(RpaError::BadIndex("a number was expected".into())),
    }
}

/// The most an index may unzip to (a game's: about 50 bytes a file).
pub const INDEX_LIMIT: u64 = 64 << 20;

/// Every file in an RPA-3.0 archive by its game path ("images/x.png").
pub fn index(path: &Path) -> Result<HashMap<String, Entry>, RpaError> {
    let mut f = BufReader::new(File::open(path)?);
    let mut head = Vec::new();
    f.by_ref().take(128).read_until(b'\n', &mut head)?;              // a header is one short line
    let head = String::from_utf8_lossy(&head);
    let parts: Vec<&str> = head.split_whitespace().collect();
    if parts.len() < 3 || parts[0] != "RPA-3.0" {
        return Err(RpaError::NotRpa3);
    }
    let off = u64::from_str_radix(parts[1], 16).map_err(|_| RpaError::NotRpa3)?;
    let key = i64::from_str_radix(parts[2], 16).map_err(|_| RpaError::NotRpa3)?;
    f.seek(SeekFrom::Start(off))?;
    let mut raw = Vec::new();
    ZlibDecoder::new(f).take(INDEX_LIMIT + 1).read_to_end(&mut raw).map_err(|e| RpaError::BadIndex(e.to_string()))?;
    if raw.len() as u64 > INDEX_LIMIT {
        return Err(RpaError::BadIndex("the index is too large".into()));
    }
    let pairs = match pickle::loads(&raw).map_err(RpaError::BadIndex)? {
        Value::Dict(pairs) => pairs,
        _ => return Err(RpaError::BadIndex("not a dict".into())),
    };
    let mut out = HashMap::new();
    for (name, ent) in pairs {
        let name = match name {
            Value::Str(s) => s,
            Value::Bytes(b) => String::from_utf8(b).map_err(|_| RpaError::BadIndex("a name that isn't UTF-8".into()))?,
            _ => return Err(RpaError::BadIndex("a name that isn't text".into())),
        };
        let first = match ent {
            Value::List(l) | Value::Tuple(l) if !l.is_empty() => l.into_iter().next().unwrap(),
            _ => return Err(RpaError::BadIndex(format!("no place for {}", name))),
        };
        let e = match first {
            Value::List(e) | Value::Tuple(e) if e.len() >= 2 => e,
            _ => return Err(RpaError::BadIndex(format!("a bad place for {}", name))),
        };
        let prefix = match e.get(2) {
            None | Some(Value::None) => Vec::new(),
            Some(Value::Bytes(b)) => b.clone(),
            Some(Value::Str(s)) => s.chars().map(|c| c as u32 as u8).collect(), // latin-1, as Ren'Py wrote it
            _ => return Err(RpaError::BadIndex(format!("a bad prefix for {}", name))),
        };
        let offset = (int(&e[0])? ^ key) as u64;
        let length = (int(&e[1])? ^ key) as u64;
        out.insert(name, Entry { offset, length, prefix });
    }
    Ok(out)
}

/// One file's bytes, in memory.
pub fn read(path: &Path, e: &Entry) -> Result<Vec<u8>, RpaError> {
    let mut f = File::open(path)?;
    f.seek(SeekFrom::Start(e.offset))?;
    let rest = e.length.checked_sub(e.prefix.len() as u64).ok_or_else(|| RpaError::BadIndex("a bad length".into()))?;
    let left = f.metadata()?.len().saturating_sub(e.offset);
    if rest > left {
        return Err(RpaError::BadIndex("the archive ends before the file".into()));
    }
    let mut out = e.prefix.clone();
    let mut body = Vec::with_capacity(rest as usize);
    f.take(rest).read_to_end(&mut body)?;
    if body.len() as u64 != rest {
        return Err(RpaError::BadIndex("the archive ends before the file".into()));
    }
    out.extend(body);
    Ok(out)
}

/// The key the kit's own packer uses (tools/scmk_pack.py): offsets and lengths are stored XORed with it.
pub const KEY: u64 = 0x4D4F_4453;

// a whole number in a pickle: LONG1, little-endian two's complement, as short as it goes
fn long1(out: &mut Vec<u8>, n: u64) {
    let mut b: Vec<u8> = n.to_le_bytes().to_vec();
    while b.len() > 1 && b[b.len() - 1] == 0 && b[b.len() - 2] & 0x80 == 0 {
        b.pop();
    }
    if b[b.len() - 1] & 0x80 != 0 {
        b.push(0);
    }
    out.push(0x8a);
    out.push(b.len() as u8);
    out.extend(b);
}

/// An RPA-3.0 archive of these files (name, bytes), as the kit's packer and Ren'Py's read it: the files, then a zlib'd
/// pickle (protocol 2) of {name: [(offset ^ key, length ^ key)]}. Written aside, then moved into place, then read back
/// and checked.
pub fn write(path: &Path, files: &[(String, Vec<u8>)]) -> Result<(), RpaError> {
    use flate2::write::ZlibEncoder;
    use flate2::Compression;
    use std::io::Write;
    let header = |off: u64| format!("RPA-3.0 {:016x} {:08x}\n", off, KEY).into_bytes();
    let mut data = header(0);
    let mut pk = vec![0x80, 2, b'}', b'('];
    for (name, bytes) in files {
        let off = data.len() as u64;
        data.extend_from_slice(bytes);
        let n = name.as_bytes();
        pk.push(b'X');
        pk.extend_from_slice(&(n.len() as u32).to_le_bytes());
        pk.extend_from_slice(n);
        pk.push(b']');
        long1(&mut pk, off ^ KEY);
        long1(&mut pk, bytes.len() as u64 ^ KEY);
        pk.push(0x86); // TUPLE2
        pk.push(b'a'); // APPEND
    }
    pk.extend_from_slice(b"u."); // SETITEMS, STOP
    let at = data.len() as u64;
    let mut z = ZlibEncoder::new(Vec::new(), Compression::default());
    z.write_all(&pk)?;
    data.extend(z.finish()?);
    data[..header(0).len()].copy_from_slice(&header(at));
    let aside = path.with_extension("rpa.writing");
    std::fs::write(&aside, &data).and_then(|_| std::fs::rename(&aside, path)).map_err(|e| {
        let _ = std::fs::remove_file(&aside);
        RpaError::Io(e)
    })?;
    let idx = index(path)?;
    for (name, bytes) in files {
        match idx.get(name) {
            Some(e) if &read(path, e)? == bytes => {}
            _ => return Err(RpaError::BadIndex(format!("{} didn't read back as written", name))),
        }
    }
    Ok(())
}
