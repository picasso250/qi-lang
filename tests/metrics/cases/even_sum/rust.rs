use std::env;
fn main() {
    let n: i64 = env::args().nth(1).unwrap().parse().unwrap_or(0);
    let mut total = 0i64;
    for i in 0..=n {
        if i % 2 == 0 {
            total += i;
        }
    }
    println!("{total}");
}
