#[diplomat::bridge]
mod ffi {
    #[diplomat::opaque]
    pub struct Counter(i64);
    pub struct Snapshot { pub count: i64, pub valid: bool }
    impl Counter {
        pub fn create(value: i64) -> Box<Counter> { Box::new(Self(value)) }
        pub fn add(&mut self, delta: i64) { self.0 += delta; }
        pub fn get(&self) -> i64 { self.0 }
        pub fn call(&self, f: impl Fn(i64) -> i64) -> i64 { f(self.0) }
        pub fn snapshot(&self) -> Snapshot { Snapshot { count: self.0, valid: true } }
    }
}
