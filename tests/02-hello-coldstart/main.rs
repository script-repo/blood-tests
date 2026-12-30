use std::io::{self, Write};

fn main() {
    let mut out = io::stdout().lock();
    out.write_all(b"hello, world\n").unwrap();
}
