use std::os::raw::{c_char, c_int};

#[no_mangle]
pub extern "C" fn yuki_rust_abi_version() -> c_int {
    1
}

#[no_mangle]
pub extern "C" fn yuki_rust_smoke_add(a: c_int, b: c_int) -> c_int {
    a + b
}

/// FFI smoke: copies input bytes into a newly allocated C string.
/// Caller frees with `yuki_rust_str_free`.
#[no_mangle]
pub extern "C" fn yuki_rust_echo(ptr: *const u8, len: usize) -> *mut c_char {
    if ptr.is_null() {
        return std::ptr::null_mut();
    }
    let bytes = unsafe { std::slice::from_raw_parts(ptr, len) };
    let mut out = Vec::with_capacity(bytes.len() + 1);
    out.extend_from_slice(bytes);
    out.push(0);
    let boxed = out.into_boxed_slice();
    Box::into_raw(boxed) as *mut c_char
}

#[no_mangle]
pub extern "C" fn yuki_rust_str_free(ptr: *mut c_char) {
    if ptr.is_null() {
        return;
    }
    unsafe {
        // length unknown here; only strings allocated by yuki_rust_echo are freed
        // via this function in current smoke API. Real APIs will return sized buffers.
        let mut len = 0usize;
        while *ptr.add(len) != 0 {
            len += 1;
        }
        let _ = Vec::from_raw_parts(ptr as *mut u8, len + 1, len + 1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn smoke_add() {
        assert_eq!(yuki_rust_smoke_add(2, 3), 5);
    }
}
