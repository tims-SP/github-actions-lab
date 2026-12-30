#[diplomat::bridge]
pub mod ffi {
    #[diplomat::cfg(supports = "callbacks")]
    pub struct CallbackProbe { pub marker: bool }
    impl CallbackProbe {
        #[diplomat::cfg(not(supports = "callback_returns_must_be_fallible"))]
        pub fn apply(callback: impl Fn(i32) -> i32, input: i32) -> i32 {
            callback(input)
        }
        #[diplomat::cfg(not(supports = "callback_returns_must_be_fallible"))]
        pub fn twice(callback: impl Fn(i32) -> i32, input: i32) -> i32 {
            callback(callback(input))
        }
    }
}
