//! A small pickle reader for plain data only: dicts, lists, tuples, numbers, strings, bytes, None, booleans.
//! An archive index holds nothing else. Any class or function lookup (GLOBAL, REDUCE, ...) is refused: that is the
//! only way a pickle runs code, so a hostile archive can at most fail to load (as tools/scmk_pack.py does in Python).
//! A hostile one can't grow without bound either: at most MAX_VALUES values (memo copies counted) and MAX_DEPTH
//! containers inside each other.

#[derive(Debug, Clone, PartialEq)]
pub enum Value {
    None,
    Bool(bool),
    Int(i64),
    Str(String),
    Bytes(Vec<u8>),
    List(Vec<Value>),
    Tuple(Vec<Value>),
    Dict(Vec<(Value, Value)>),
}

/// Values in one pickle (a game's index: about six a file).
pub const MAX_VALUES: u64 = 4_000_000;
/// Containers inside each other (an index: three).
pub const MAX_DEPTH: u32 = 64;

/// A value on the stack with how deep it is and how many values it holds (itself included).
#[derive(Clone)]
struct Held {
    v: Value,
    depth: u32,
    size: u64,
}

enum Item {
    Mark,
    V(Held),
}

struct Reader<'a> {
    data: &'a [u8],
    pos: usize,
}

impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> Result<&'a [u8], String> {
        let end = self.pos.checked_add(n).filter(|e| *e <= self.data.len()).ok_or("the pickle ends too soon")?;
        let s = &self.data[self.pos..end];
        self.pos = end;
        Ok(s)
    }
    fn byte(&mut self) -> Result<u8, String> {
        Ok(self.take(1)?[0])
    }
    fn u16(&mut self) -> Result<usize, String> {
        let b = self.take(2)?;
        Ok(u16::from_le_bytes([b[0], b[1]]) as usize)
    }
    fn u32(&mut self) -> Result<usize, String> {
        let b = self.take(4)?;
        Ok(u32::from_le_bytes([b[0], b[1], b[2], b[3]]) as usize)
    }
    fn u64(&mut self) -> Result<usize, String> {
        let b = self.take(8)?;
        let mut a = [0u8; 8];
        a.copy_from_slice(b);
        usize::try_from(u64::from_le_bytes(a)).map_err(|_| "a length too large".to_string())
    }
    fn line(&mut self) -> Result<&'a [u8], String> {
        let start = self.pos;
        while self.byte()? != b'\n' {}
        Ok(&self.data[start..self.pos - 1])
    }
}

fn text(b: &[u8]) -> Result<String, String> {
    String::from_utf8(b.to_vec()).map_err(|_| "a string that isn't UTF-8".to_string())
}

fn leaf(v: Value) -> Held {
    Held { v, depth: 0, size: 1 }
}

fn container(v: Value, items: &[Held]) -> Result<Held, String> {
    let depth = 1 + items.iter().map(|h| h.depth).max().unwrap_or(0);
    if depth > MAX_DEPTH {
        return Err("containers too deep".into());
    }
    Ok(Held { v, depth, size: 1 + items.iter().map(|h| h.size).sum::<u64>() })
}

fn pop(stack: &mut Vec<Item>) -> Result<Held, String> {
    match stack.pop() {
        Some(Item::V(h)) => Ok(h),
        _ => Err("a value was expected".into()),
    }
}

fn since_mark(stack: &mut Vec<Item>) -> Result<Vec<Held>, String> {
    let mut out = Vec::new();
    loop {
        match stack.pop() {
            Some(Item::Mark) => break,
            Some(Item::V(h)) => out.push(h),
            None => return Err("no mark".into()),
        }
    }
    out.reverse();
    Ok(out)
}

/// Adds items to the container on top of the stack (a list's or a dict's), keeping its depth and size.
fn grow(stack: &mut [Item], items: Vec<Held>, as_pairs: bool) -> Result<(), String> {
    let top = match stack.last_mut() {
        Some(Item::V(h)) => h,
        _ => return Err("a container was expected".into()),
    };
    let depth = items.iter().map(|h| h.depth + 1).max().unwrap_or(0);
    if depth > MAX_DEPTH {
        return Err("containers too deep".into());
    }
    top.depth = top.depth.max(depth);
    top.size += items.iter().map(|h| h.size).sum::<u64>();
    match (&mut top.v, as_pairs) {
        (Value::List(l), false) => l.extend(items.into_iter().map(|h| h.v)),
        (Value::Dict(d), true) => {
            let mut it = items.into_iter();
            while let (Some(k), Some(v)) = (it.next(), it.next()) {
                d.push((k.v, v.v));
            }
        }
        _ => return Err("an item added to something that can't hold it".into()),
    }
    Ok(())
}

fn long(b: &[u8]) -> Result<i64, String> {
    // LONG1: little-endian two's complement, at most 8 bytes here
    if b.len() > 8 {
        return Err("a number too large".into());
    }
    let mut v: i64 = 0;
    for (i, x) in b.iter().enumerate() {
        v |= (*x as i64) << (8 * i);
    }
    if !b.is_empty() && b.len() < 8 && b[b.len() - 1] & 0x80 != 0 {
        v -= 1i64 << (8 * b.len());
    }
    Ok(v)
}

/// The plain data in a pickle, or why not.
pub fn loads(data: &[u8]) -> Result<Value, String> {
    let mut r = Reader { data, pos: 0 };
    let mut stack: Vec<Item> = Vec::new();
    let mut memo: std::collections::HashMap<usize, Held> = std::collections::HashMap::new();
    let mut made: u64 = 0;
    loop {
        let op = r.byte()?;
        let mut new: Option<Held> = None;
        match op {
            0x80 => {
                r.byte()?;
            } // PROTO
            0x95 => {
                r.take(8)?;
            } // FRAME
            b'.' => return pop(&mut stack).map(|h| h.v), // STOP
            b'(' => stack.push(Item::Mark),
            b'}' => new = Some(container(Value::Dict(Vec::new()), &[])?),
            b']' => new = Some(container(Value::List(Vec::new()), &[])?),
            b')' => new = Some(container(Value::Tuple(Vec::new()), &[])?),
            b'N' => new = Some(leaf(Value::None)),
            0x88 => new = Some(leaf(Value::Bool(true))),
            0x89 => new = Some(leaf(Value::Bool(false))),
            b'J' => new = Some(leaf(Value::Int(r.u32()? as u32 as i32 as i64))),
            b'K' => new = Some(leaf(Value::Int(r.byte()? as i64))),
            b'M' => new = Some(leaf(Value::Int(r.u16()? as i64))),
            0x8a => {
                let n = r.byte()? as usize;
                new = Some(leaf(Value::Int(long(r.take(n)?)?)))
            }
            b'X' => {
                let n = r.u32()?;
                new = Some(leaf(Value::Str(text(r.take(n)?)?)))
            }
            0x8c => {
                let n = r.byte()? as usize;
                new = Some(leaf(Value::Str(text(r.take(n)?)?)))
            }
            0x8d => {
                let n = r.u64()?;
                new = Some(leaf(Value::Str(text(r.take(n)?)?)))
            }
            b'U' | b'C' => {
                let n = r.byte()? as usize;
                new = Some(leaf(Value::Bytes(r.take(n)?.to_vec())))
            }
            b'T' | b'B' => {
                let n = r.u32()?;
                new = Some(leaf(Value::Bytes(r.take(n)?.to_vec())))
            }
            0x8e => {
                let n = r.u64()?;
                new = Some(leaf(Value::Bytes(r.take(n)?.to_vec())))
            }
            0x85..=0x87 => {
                let n = (op - 0x84) as usize;
                let mut items = Vec::new();
                for _ in 0..n {
                    items.push(pop(&mut stack)?);
                }
                items.reverse();
                let h = container(Value::Tuple(Vec::new()), &items)?;
                new = Some(Held { v: Value::Tuple(items.into_iter().map(|h| h.v).collect()), ..h })
            }
            b't' | b'l' => {
                let items = since_mark(&mut stack)?;
                let h = container(Value::None, &items)?;
                let vals = items.into_iter().map(|h| h.v).collect();
                new = Some(Held { v: if op == b't' { Value::Tuple(vals) } else { Value::List(vals) }, ..h })
            }
            b'd' => {
                let items = since_mark(&mut stack)?;
                let h = container(Value::None, &items)?;
                let mut pairs = Vec::new();
                let mut it = items.into_iter();
                while let (Some(k), Some(v)) = (it.next(), it.next()) {
                    pairs.push((k.v, v.v));
                }
                new = Some(Held { v: Value::Dict(pairs), ..h })
            }
            b'a' => {
                let v = pop(&mut stack)?;
                grow(&mut stack, vec![v], false)?
            }
            b'e' => {
                let items = since_mark(&mut stack)?;
                grow(&mut stack, items, false)?
            }
            b's' => {
                let v = pop(&mut stack)?;
                let k = pop(&mut stack)?;
                grow(&mut stack, vec![k, v], true)?
            }
            b'u' => {
                let items = since_mark(&mut stack)?;
                grow(&mut stack, items, true)?
            }
            b'q' | b'r' | 0x94 | b'p' => {
                let i = match op {
                    b'q' => r.byte()? as usize,
                    b'r' => r.u32()?,
                    b'p' => text(r.line()?)?.trim().parse().map_err(|_| "a bad memo number")?,
                    _ => memo.len(),
                };
                let h = match stack.last() {
                    Some(Item::V(h)) => h,
                    _ => return Err("nothing to memoize".into()),
                };
                made = made.saturating_add(h.size);                 // the memo keeps a copy too
                if made > MAX_VALUES {
                    return Err("the index is too large".into());
                }
                memo.insert(i, h.clone());
            }
            b'h' | b'j' | b'g' => {
                let i = match op {
                    b'h' => r.byte()? as usize,
                    b'j' => r.u32()?,
                    _ => text(r.line()?)?.trim().parse().map_err(|_| "a bad memo number")?,
                };
                let h = memo.get(&i).ok_or("an unknown memo")?;
                // a copy: counted in full, so copies of copies can't grow without bound
                made = made.saturating_add(h.size);
                if made > MAX_VALUES {
                    return Err("the index is too large".into());
                }
                stack.push(Item::V(h.clone()))
            }
            _ => return Err(format!("not plain data (pickle op {:#04x})", op)),
        }
        if let Some(h) = new {
            made += 1;
            if made > MAX_VALUES {
                return Err("the index is too large".into());
            }
            stack.push(Item::V(h));
        }
    }
}
