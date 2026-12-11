fn main() {
    let v = core::char::UNICODE_VERSION;
    println!("V {}.{}.{}", v.0, v.1, v.2);
    // alphanumeric ranges
    let mut start: Option<u32> = None;
    let mut prev = 0u32;
    for cp in 0u32..=0x10FFFF {
        let ok = char::from_u32(cp).map(|c| c.is_alphanumeric()).unwrap_or(false);
        match (ok, start) {
            (true, None) => start = Some(cp),
            (false, Some(s)) => { println!("A {:X} {:X}", s, prev); start = None; }
            _ => {}
        }
        if ok { prev = cp; }
    }
    if let Some(s) = start { println!("A {:X} {:X}", s, prev); }
    // lowercase mappings (char::to_lowercase, context-free)
    for cp in 0u32..=0x10FFFF {
        if let Some(c) = char::from_u32(cp) {
            let low: String = c.to_lowercase().collect();
            if low != c.to_string() {
                let hex: Vec<String> = low.chars().map(|x| format!("{:X}", x as u32)).collect();
                println!("L {:X} {}", cp, hex.join(","));
            }
        }
    }
    // Case_Ignorable (C) and Cased-but-not-ignorable (K), read back from str::to_lowercase's
    // final-sigma rule: X+"Σ" ends in ς iff X is cased and not ignorable; "A"+X+"Σ" ends in ς
    // iff X is ignorable or cased.
    let mut cls: Vec<u8> = vec![0; 0x110000];
    for cp in 0u32..=0x10FFFF {
        if let Some(c) = char::from_u32(cp) {
            let f1 = format!("{}\u{3A3}", c).to_lowercase().ends_with('\u{3C2}');
            let f2 = format!("A{}\u{3A3}", c).to_lowercase().ends_with('\u{3C2}');
            cls[cp as usize] = if f1 { 2 } else if f2 { 1 } else { 0 };
        }
    }
    for (tag, want) in [("C", 1u8), ("K", 2u8)] {
        let mut start: Option<u32> = None;
        for cp in 0u32..=0x110000 {
            let on = cp <= 0x10FFFF && cls[cp as usize] == want;
            match (on, start) {
                (true, None) => start = Some(cp),
                (false, Some(s)) => { println!("{} {:X} {:X}", tag, s, cp - 1); start = None; }
                _ => {}
            }
        }
    }
    // final sigma check: str::to_lowercase context behaviour
    println!("S {:?} {:?} {:?}", "ΑΣ".to_lowercase(), "ΑΣΑ".to_lowercase(), "Σ".to_lowercase());
}
