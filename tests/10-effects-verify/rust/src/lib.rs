use std::collections::HashMap;
use std::fs;
use std::io;
use std::time::{SystemTime, UNIX_EPOCH};

#[derive(Debug, PartialEq, Eq)]
pub enum Decision {
    Allowed { remaining: u64 },
    Denied { retry_after_s: u64 },
}

// SCAFFOLD:BEGIN
pub trait Fs {
    fn read_text(&self, path: &str) -> io::Result<String>;
    fn write_text(&mut self, path: &str, content: &str) -> io::Result<()>;
}

pub trait Clock {
    fn now_sec(&self) -> u64;
}

pub struct RealFs;
impl Fs for RealFs {
    fn read_text(&self, path: &str) -> io::Result<String> {
        fs::read_to_string(path)
    }
    fn write_text(&mut self, path: &str, content: &str) -> io::Result<()> {
        fs::write(path, content)
    }
}

pub struct RealClock;
impl Clock for RealClock {
    fn now_sec(&self) -> u64 {
        SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs()
    }
}
// SCAFFOLD:END

pub fn check_quota<F: Fs, C: Clock>(
    fs: &mut F,
    clk: &C,
    cfg_path: &str,
    log_path: &str,
) -> Result<Decision, String> {
    let cfg = fs.read_text(cfg_path).map_err(|e| e.to_string())?;
    let mut parts = cfg.trim().split(',');
    let max_req: u64 = parts.next().unwrap().trim().parse().map_err(|e: std::num::ParseIntError| e.to_string())?;
    let window_s: u64 = parts.next().unwrap().trim().parse().map_err(|e: std::num::ParseIntError| e.to_string())?;
    let now_s = clk.now_sec();

    let existing = fs.read_text(log_path).unwrap_or_default();
    let mut kept: Vec<u64> = Vec::new();
    let mut oldest = now_s;
    for line in existing.lines() {
        let t = line.trim();
        if t.is_empty() { continue; }
        let ts: u64 = t.parse().map_err(|e: std::num::ParseIntError| e.to_string())?;
        if now_s >= ts && (now_s - ts) < window_s {
            kept.push(ts);
            if ts < oldest { oldest = ts; }
        }
    }

    if (kept.len() as u64) < max_req {
        kept.push(now_s);
        let mut out = String::new();
        for ts in &kept {
            out.push_str(&format!("{}\n", ts));
        }
        fs.write_text(log_path, &out).map_err(|e| e.to_string())?;
        Ok(Decision::Allowed { remaining: max_req - (kept.len() as u64) })
    } else {
        let elapsed = now_s - oldest;
        let retry = if window_s > elapsed { window_s - elapsed } else { 1 };
        Ok(Decision::Denied { retry_after_s: retry })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // SCAFFOLD:BEGIN
    struct MemFs {
        files: HashMap<String, String>,
    }
    impl MemFs {
        fn new() -> Self { Self { files: HashMap::new() } }
    }
    impl Fs for MemFs {
        fn read_text(&self, path: &str) -> io::Result<String> {
            self.files.get(path).cloned().ok_or_else(|| io::Error::new(io::ErrorKind::NotFound, "not found"))
        }
        fn write_text(&mut self, path: &str, content: &str) -> io::Result<()> {
            self.files.insert(path.to_string(), content.to_string());
            Ok(())
        }
    }

    struct FixedClock { now: u64 }
    impl Clock for FixedClock {
        fn now_sec(&self) -> u64 { self.now }
    }
    // SCAFFOLD:END

    #[test]
    fn test_quota_in_memory() {
        let mut fs = MemFs::new();
        let clk = FixedClock { now: 1000 };
        fs.write_text("quota.cfg", "3,60\n").unwrap();
        assert_eq!(check_quota(&mut fs, &clk, "quota.cfg", "hits.log").unwrap(), Decision::Allowed { remaining: 2 });
        assert_eq!(check_quota(&mut fs, &clk, "quota.cfg", "hits.log").unwrap(), Decision::Allowed { remaining: 1 });
        assert_eq!(check_quota(&mut fs, &clk, "quota.cfg", "hits.log").unwrap(), Decision::Allowed { remaining: 0 });
        assert_eq!(check_quota(&mut fs, &clk, "quota.cfg", "hits.log").unwrap(), Decision::Denied { retry_after_s: 60 });
    }
}
