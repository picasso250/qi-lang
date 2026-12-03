use std::env;
fn main() {
    let input = env::args().nth(1).unwrap();
    let mut total = 0i64;
    for item in input.split(',') {
        if let Ok(n) = item.parse::<i64>() {
            total += n;
        }
    }
    println!("{total}");
}
