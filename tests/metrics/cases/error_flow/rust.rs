use std::env;
#[derive(Debug)]
enum FetchError {
    NotFound,
    PermissionDenied,
}
fn get(path: &str) -> Result<String, FetchError> {
    if path == "missing" {
        return Err(FetchError::NotFound);
    }
    if path == "denied" {
        return Err(FetchError::PermissionDenied);
    }
    Ok(format!("data:{path}"))
}
fn load(path: &str) -> Result<String, FetchError> {
    get(path)
}
fn main() {
    let path = env::args().nth(1).unwrap();
    match load(&path) {
        Ok(value) => println!("OK:{value}"),
        Err(FetchError::NotFound) => println!("ERR:missing"),
        Err(FetchError::PermissionDenied) => println!("ERR:denied"),
    }
}
