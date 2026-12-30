(module
 (import "provider" "step" (func $step (param i32) (result i32)))
 (func (export "run") (param $n i32) (result i32) (local $v i32) (local $i i32)
  i32.const 1 local.set $v
  block $end loop $loop
    local.get $i local.get $n i32.ge_u br_if $end
    local.get $v call $step local.set $v
    local.get $i i32.const 1 i32.add local.set $i
    br $loop
  end end
  local.get $v))
