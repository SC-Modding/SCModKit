//! The game's .rpa archives (RPA-3.0), read only and in memory: the Studio never writes a game file.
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
