use rune::Env;
use rune_embed::{ColorSpec,HeadlessEmbed,NodeId,NodeKind,NodeProps,PropChange,PropsPatch,TreeOp,TreeSpec};
use serde_json::{json,Value};

fn sample(host:&HeadlessEmbed)->([f32;4],[f32;4]) {
    let matches:Vec<_>=host.runtime().instances().iter().filter(|q|
        (q.rect[3]-30.).abs()<0.01 && q.rect[2]>0. && q.fill[3]>0.98
    ).collect();
    assert_eq!(matches.len(),1,"expected exactly one painted fixture rectangle");
    let q=matches[0];
    assert!(q.rect.iter().chain(q.fill.iter()).all(|x| x.is_finite()));
    (q.rect,q.fill)
}
fn close(rect:[f32;4],fill:[f32;4],w:f32,target:[f32;4])->bool {
    rect.iter().zip([0.,0.,w,30.]).all(|(a,b)|(*a-b).abs()<0.01)
        && fill.iter().zip(target).all(|(a,b)|(*a-b).abs()<0.02)
}
fn main(){
    let mut rows:Vec<Value>=Vec::new();
    for hz in [60u32,120] {
        for reduced in [false,true] {
            for instant in [false,true] {
                for geometry in [false,true] {
                    for rep in 0..2 {
                        let mut host=HeadlessEmbed::new((100.,100.),Env::new(true,1.));
                        host.runtime_mut().set_system_reduced_motion(reduced);
                        let root=TreeSpec::new(NodeId(1),NodeKind::Col).props(NodeProps{w_full:true,h_full:true,..Default::default()})
                            .child(TreeSpec::new(NodeId(2),NodeKind::Box).props(NodeProps{
                                w:Some(40.),h:Some(30.),fill:Some(ColorSpec::Hex("#0000ff".into())),..Default::default()}));
                        host.replace_tree(root).unwrap();
                        for _ in 0..(hz*2) {host.frame(1./f64::from(hz));}
                        let (r,c)=sample(&host);
                        assert!(close(r,c,40.,[0.,0.,1.,1.]),"initial fixture incorrect");
                        assert_eq!(host.runtime().reduced_motion(),reduced,"reduced-motion preference did not reach committed runtime");
                        let target_w=if geometry {20.}else{40.};
                        let mut patch=PropsPatch{fill:PropChange::Set(ColorSpec::Hex("#ff0000".into())),..Default::default()};
                        if geometry {patch.w=PropChange::Set(target_w);}
                        let ops=[TreeOp::PatchProps{id:NodeId(2),patch}];
                        if instant {
                            host.runtime_mut().update_if(|state,tx| {
                                tx.instant();
                                state.apply_ops(&ops,tx).expect("instant transaction")
                            });
                        } else {assert!(host.apply_ops(&ops).unwrap());}
                        assert_eq!(host.store().props_of(NodeId(2)).unwrap().fill,Some(ColorSpec::Hex("#ff0000".into())));
                        let mut samples=Vec::new();
                        let mut stable_start=None;
                        let mut streak=0u32;
                        for frame in 1..=(hz*2) {
                            host.frame(1./f64::from(hz));
                            let (r,c)=sample(&host);
                            let reached=close(r,c,target_w,[1.,0.,0.,1.]);
                            if reached {streak+=1;if streak==1 {stable_start=Some(frame);}} else {streak=0;stable_start=None;}
                            samples.push(json!({"frame":frame,"simulated_ms":f64::from(frame)*1000./f64::from(hz),"rect":r,"fill":c,"target":reached}));
                        }
                        let first=samples[0]["target"].as_bool().unwrap();
                        rows.push(json!({"hz":hz,"reduced_motion":reduced,"explicit_instant":instant,"geometry_patch":geometry,"rep":rep,
                            "first_frame_correct":first,"settled":streak>=5,"final_stable_from_frame":stable_start,"samples":samples}));
                    }
                }
            }
        }
    }
    let instant_ok=rows.iter().filter(|r|r["explicit_instant"]==true).all(|r|r["first_frame_correct"]==true && r["settled"]==true);
    let settle_ok=rows.iter().all(|r|r["settled"]==true);
    println!("{}",json!({"status":"observed","scope":"Rune public headless transaction semantics; simulated frame dt, not wall clock or paired benchmark",
        "explicit_instant_all_first_frame":instant_ok,"all_settled":settle_ok,"rows":rows}));
}
