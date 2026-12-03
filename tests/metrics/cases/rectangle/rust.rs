use std::env;
struct Rect {
    width: i64,
    height: i64,
}
fn area(r: &Rect) -> i64 {
    r.width * r.height
}
fn perimeter(r: &Rect) -> i64 {
    2 * (r.width + r.height)
}
fn main() {
    let arg = env::args().nth(1).unwrap();
    let parts: Vec<_> = arg.split(':').collect();
    let r = Rect {
        width: parts[0].parse().unwrap_or(0),
        height: parts[1].parse().unwrap_or(0),
    };
    println!("{}:{}", area(&r), perimeter(&r));
}
