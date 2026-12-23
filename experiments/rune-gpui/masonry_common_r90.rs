pub const W:u32=256;
pub const H:u32=240;
pub const OFFSETS:[i32;7]=[0,37,179,1000,20000,179,0];
#[derive(Clone,Copy)] pub struct Tile{pub id:usize,pub x:i32,pub y:i32,pub h:i32}
pub fn visible(offset:i32)->Vec<Tile>{
    let mut bottom=[4i32;3]; let mut result=Vec::new();
    for id in 0..10000 {
        let c=(0..3).min_by_key(|&c|(bottom[c],c)).unwrap();
        let h=40+((id*17)%9) as i32*8;
        let y=bottom[c]; bottom[c]+=h+4;
        if y+h>offset && y<offset+H as i32 {result.push(Tile{id,x:4+84*c as i32,y:y-offset,h});}
    }
    assert!(!result.is_empty() && result.len()<=24); result
}
pub fn pixels(t:Tile,bgra:bool)->Vec<u8>{
    let colors=[[255,0,0],[0,255,0],[0,0,255],[255,255,0],[0,255,255],[255,0,255]];
    let mut out=Vec::with_capacity(80*t.h as usize*4);
    for y in 0..t.h as usize {for x in 0..80 {let [r,g,b]=colors[(t.id+x/20+y/12)%6];out.extend_from_slice(&if bgra{[b,g,r,255]}else{[r,g,b,255]});}}
    out
}
