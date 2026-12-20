use std::cmp::Ordering;
use std::os::raw::c_int;
use std::slice;

const TIER_BONUS: f64 = 1000.0;
const DEPTH_PENALTY: f64 = 2.5;

#[repr(C)]
#[derive(Clone, Copy)]
pub struct QoHit {
    pub index: u32,
    pub score: f64,
}

pub struct QuickOpenIndex {
    // lowercased paths, contiguous; offsets per entry
    lowers: Vec<u8>,
    lower_offs: Vec<u32>,
    // original paths for tie-break? no, Python has paths; we return index.
    basenames: Vec<u32>, // start index in lower bytes for basename
    lens: Vec<u32>,
    tiers: Vec<u8>,
    depths: Vec<f32>,
}

fn basename_start(bytes: &[u8]) -> u32 {
    match bytes.iter().rposition(|&b| b == b'/' ) {
        Some(i) => (i + 1) as u32,
        None => 0,
    }
}

#[no_mangle]
pub extern "C" fn yuki_rust_abi_version() -> c_int {
    2
}

#[no_mangle]
pub extern "C" fn yuki_rust_smoke_add(a: c_int, b: c_int) -> c_int {
    a + b
}

/// Build index from NUL-delimited lowercased paths.
/// `lowers` points to bytes containing N entries separated by '\0' (final optional).
/// `tiers`/`depths` have n entries. Returns opaque handle.
#[no_mangle]
pub extern "C" fn yuki_qo_index_build(
    lowers: *const u8,
    lowers_len: usize,
    n: u32,
    tiers: *const u8,
    depths: *const f32,
) -> *mut QuickOpenIndex {
    if lowers.is_null() || (n > 0 && (tiers.is_null() || depths.is_null())) {
        return std::ptr::null_mut();
    }
    let lb = unsafe { slice::from_raw_parts(lowers, lowers_len) };
    let tiers_s = unsafe { slice::from_raw_parts(tiers, n as usize) };
    let depths_s = unsafe { slice::from_raw_parts(depths, n as usize) };
    let mut lower_offs = Vec::with_capacity(n as usize);
    let mut basenames = Vec::with_capacity(n as usize);
    let mut lens = Vec::with_capacity(n as usize);
    let mut start: usize = 0;
    let mut count: u32 = 0;
    let mut i: usize = 0;
    while i <= lb.len() && count < n {
        if i == lb.len() || lb[i] == 0 {
            let end = i;
            let slice_b = &lb[start..end];
            lower_offs.push(start as u32);
            basenames.push(start as u32 + basename_start(slice_b));
            lens.push((end - start) as u32);
            count += 1;
            start = i + 1;
        }
        i += 1;
    }
    if count != n {
        // malformed input
        // still accept what we parsed? better fail safe
        // but keep robust
        while (count as usize) < (n as usize) {
            lower_offs.push(lb.len() as u32);
            basenames.push(lb.len() as u32);
            lens.push(0);
            count += 1;
        }
    }
    let idx = Box::new(QuickOpenIndex {
        lowers: lb.to_vec(),
        lower_offs,
        basenames,
        lens,
        tiers: tiers_s.to_vec(),
        depths: depths_s.to_vec(),
    });
    Box::into_raw(idx)
}

#[no_mangle]
pub extern "C" fn yuki_qo_index_free(ptr: *mut QuickOpenIndex) {
    if ptr.is_null() { return; }
    unsafe { drop(Box::from_raw(ptr)); }
}

fn score_one(q: &[u8], path: &[u8], basename_start: usize, tier: u8, depth: f32) -> Option<f64> {
    if q.is_empty() { return None; }
    let mut matches: Vec<usize> = Vec::with_capacity(q.len());
    let mut qi: usize = 0;
    let mut i: usize = 0;
    while i < path.len() && qi < q.len() {
        if path[i] == q[qi] {
            matches.push(i);
            qi += 1;
        }
        i += 1;
    }
    if qi < q.len() { return None; }
    let mut score: f64 = 0.0;
    let mut max_run: usize = 1;
    let mut cur_run: usize = 1;
    let mut j: usize = 1;
    while j < matches.len() {
        if matches[j] == matches[j - 1] + 1 {
            cur_run += 1;
            if cur_run > max_run { max_run = cur_run; }
        } else {
            cur_run = 1;
        }
        j += 1;
    }
    score += (max_run as f64) * 10.0;
    let span = (matches[matches.len() - 1] - matches[0] + 1) as f64;
    score -= span * 0.5;
    let mut in_basename = true;
    for &m in matches.iter() {
        if m < basename_start { in_basename = false; break; }
    }
    if in_basename { score += 20.0; }
    // basename startswith query
    if path.len() >= basename_start + q.len() && &path[basename_start..basename_start + q.len()] == q {
        score += 30.0;
    }
    score -= (path.len() as f64) * 0.01;
    if tier == 0 { score += TIER_BONUS; } else { score += 0.0; }
    score -= (depth as f64) * DEPTH_PENALTY;
    Some(score)
}

/// Query index. Writes top `limit` hits into out_hits (index, score) sorted best-first
/// by score desc, then index asc (stable path tie handled by caller using index->path).
/// Returns number of hits written.
#[no_mangle]
pub extern "C" fn yuki_qo_index_query(
    ptr: *const QuickOpenIndex,
    query: *const u8,
    query_len: usize,
    limit: u32,
    out_hits: *mut QoHit,
) -> u32 {
    if ptr.is_null() || query.is_null() || query_len == 0 || out_hits.is_null() || limit == 0 {
        return 0;
    }
    let idx = unsafe { &*ptr };
    let q = unsafe { slice::from_raw_parts(query, query_len) };
    // lowercase query (ASCII fast path; unicode parity handled by Python fallback path?)
    // Python lowercases; we must match. Do simple ASCII lowercase + UTF-8 byte-preserving for non-ascii.
    let ql: Vec<u8> = q.iter().map(|b| b.to_ascii_lowercase()).collect();
    let mut scored: Vec<QoHit> = Vec::new();
    let n = idx.lower_offs.len();
    let mut k: usize = 0;
    while k < n {
        let off = idx.lower_offs[k] as usize;
        let len = idx.lens[k] as usize;
        if off + len > idx.lowers.len() { k += 1; continue; }
        let path = &idx.lowers[off..off + len];
        let bstart = (idx.basenames[k] as usize).saturating_sub(off);
        let tier = *idx.tiers.get(k).unwrap_or(&0);
        let depth = *idx.depths.get(k).unwrap_or(&0.0);
        if let Some(score) = score_one(&ql, path, bstart, tier, depth) {
            scored.push(QoHit { index: k as u32, score });
        }
        k += 1;
    }
    scored.sort_by(|a, b| {
        match b.score.partial_cmp(&a.score).unwrap_or(Ordering::Equal) {
            Ordering::Equal => a.index.cmp(&b.index),
            other => other,
        }
    });
    let take = std::cmp::min(limit as usize, scored.len());
    let out = unsafe { slice::from_raw_parts_mut(out_hits, take) };
    out.copy_from_slice(&scored[..take]);
    take as u32
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn smoke_add() { assert_eq!(yuki_rust_smoke_add(2, 3), 5); }
    #[test]
    fn query_basic() {
        let lowers = b"src/main.py\0src/util.py\0readme.md\0";
        let tiers = [0u8,0,0];
        let depths = [2.0f32,2.0,0.0];
        let h = yuki_qo_index_build(lowers.as_ptr(), lowers.len(), 3, tiers.as_ptr(), depths.as_ptr());
        assert!(!h.is_null());
        let mut out = [QoHit{index:0,score:0.0}; 10];
        let n = yuki_qo_index_query(h, b"main".as_ptr(), 4, 10, out.as_mut_ptr());
        assert_eq!(n, 1);
        assert_eq!(out[0].index, 0);
        yuki_qo_index_free(h);
    }
    #[test]
    fn query_empty_returns_zero() {
        let lowers = b"src/main.py\0src/util.py\0";
        let tiers = [0u8, 0];
        let depths = [1.0f32, 1.0];
        let h = yuki_qo_index_build(lowers.as_ptr(), lowers.len(), 2, tiers.as_ptr(), depths.as_ptr());
        assert!(!h.is_null());
        let mut out = [QoHit{index:0, score:0.0}; 10];
        let n = yuki_qo_index_query(h, b"".as_ptr(), 0, 10, out.as_mut_ptr());
        assert_eq!(n, 0);
        yuki_qo_index_free(h);
    }
}
