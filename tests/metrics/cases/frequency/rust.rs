use std::{collections::HashMap, env};
fn main() {
    let arg = env::args().nth(1).unwrap();
    let mut counts = HashMap::<&str, i64>::new();
    for word in arg.split(',') {
        *counts.entry(word).or_default() += 1;
    }
    println!(
        "{},{},{}",
        counts.get("red").copied().unwrap_or(0),
        counts.get("blue").copied().unwrap_or(0),
        counts.get("green").copied().unwrap_or(0)
    );
}
