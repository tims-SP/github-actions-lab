(module
 (func (export "step") (param i32) (result i32)
  local.get 0 i32.const 1664525 i32.mul i32.const 1013904223 i32.add))
