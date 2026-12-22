//! R20: actual Cavetto Scene/HostEvent + Rune public headless embedding, with lossless per-host node ID translation.
//! Narrow Lab adapter: supported fixture subset only, no native host or JS runtime.
use cavetto_scene_mutation::{Scene, ui_backend::{UiHostState, build_dispatch_chain}};
use rune::Env;
use rune_embed::{ColorSpec, EmbedEvent, HeadlessEmbed, NodeId, NodeKind, NodeProps, PropChange, PropsPatch, TreeOp, TreeSpec};
use serde_json::{json, Value};
use std::collections::BTreeMap;

// Both IDs exceed u32 and share the same low 32 bits: truncation would alias.
const ROOT: u64 = 0x1_0000_0002;
const BUTTON: u64 = 0x2_0000_0002;

#[derive(Default)]
struct IdMap {
    forward: BTreeMap<u64, u32>,
    reverse: Vec<u64>,
}
impl IdMap {
    fn intern(&mut self, id: u64) -> NodeId {
        if let Some(&local) = self.forward.get(&id) { return NodeId(local); }
        let local = u32::try_from(self.reverse.len()).expect("Rune ID capacity exhausted")
            .checked_add(1).expect("Rune ID capacity exhausted");
        self.forward.insert(id, local);
        self.reverse.push(id);
        NodeId(local)
    }
    fn local(&self, id: u64) -> NodeId { NodeId(*self.forward.get(&id).expect("mapped scene node")) }
    fn original(&self, NodeId(id): NodeId) -> Option<u64> {
        id.checked_sub(1).and_then(|index| self.reverse.get(index as usize)).copied()
    }
}

fn batch(scene: &mut Scene, v: Value) {
    scene.apply_batch(v.as_array().expect("batch array")).expect("valid scene batch");
}
fn color(scene: &Scene) -> String {
    scene.node(BUTTON).unwrap().attrs["background"].as_str().unwrap().to_owned()
}
fn node_spec(scene: &Scene, n: u64, ids: &mut IdMap) -> TreeSpec {
    let node = scene.node(n).unwrap();
    let kind = match node.kind.as_str() {
        "fragment" => NodeKind::Col,
        "element" if node.name == "box" => NodeKind::Box,
        other => panic!("unsupported fixture node: {other}"),
    };
    let props = if n == scene.root_id().unwrap() {
        NodeProps { w_full: true, h_full: true, ..Default::default() }
    } else {
        NodeProps {
            w: Some(node.attrs["width"].as_f64().unwrap() as f32),
            h: Some(node.attrs["height"].as_f64().unwrap() as f32),
            fill: Some(ColorSpec::Hex(node.attrs["background"].as_str().unwrap().to_owned())),
            on_press: scene.has_listener(n, "click"),
            ..Default::default()
        }
    };
    let mut spec = TreeSpec::new(ids.intern(n), kind).props(props);
    if let Some(key) = node.attrs.get("id").and_then(Value::as_str) { spec = spec.key(key); }
    for child in &node.children { spec = spec.child(node_spec(scene, *child, ids)); }
    spec
}
fn same_rect(a: [f32; 4], b: [f32; 4]) -> bool {
    a.iter().zip(b).all(|(x,y)|(*x-y).abs()<0.01)
}
fn assert_frame(host: &HeadlessEmbed, expected: [f32; 4]) -> [f32; 4] {
    // R19 original failed on the inspection API before testing the draw list.
    // Validate the actual first-frame paint separately; log the inspection API result.
    let instances = host.runtime().instances();
    let reported = host.node_rect(NodeId(2));
    eprintln!("node_rect={reported:?}; draw list count={}; expected fill={expected:?}", instances.len());
    for q in instances.iter().take(8) {
        eprintln!("draw rect={:?}, fill={:?}", q.rect, q.fill);
    }
    let matches: Vec<_> = instances.iter().filter(|q| {
        q.rect.iter().all(|v| v.is_finite())
        && q.rect[0]>=0. && q.rect[1]>=0.
        && (q.rect[2]-40.).abs()<0.01 && (q.rect[3]-30.).abs()<0.01
        && q.rect[0]+q.rect[2]<=100.01 && q.rect[1]+q.rect[3]<=100.01
        && q.fill.iter().zip(expected).all(|(a,b)|(*a-b).abs()<0.02)
    }).collect();
    assert_eq!(matches.len(), 1, "expected one actual draw primitive with fixture geometry and color");
    let rect = matches[0].rect;
    if let Some(named) = reported {
        assert!(same_rect(named,rect), "node_rect and draw list disagree: {named:?} vs {rect:?}");
    }
    rect
}
fn check_layout_report(host: &mut HeadlessEmbed, key: &str, expected: [f32; 4]) {
    // The pinned upstream embed host tests request layout reports explicitly.
    // A real node-ID keyed layout event must agree with the actual paint, even
    // if the separate node_rect inspection API is unavailable.
    assert!(host.drain_events().is_empty());
    host.want_rects([NodeId(2)]).unwrap();
    let mut seen = false;
    for _ in 0..4 {
        host.frame(1./60.);
        for e in host.drain_events() {
            eprintln!("layout event {e:?}");
            match e {
                EmbedEvent::LayoutRect { id, key: actual_key, rect, scale } => {
                    assert_eq!(id,NodeId(2));
                    assert_eq!(actual_key.as_deref(),Some(key));
                    assert!((scale-1.).abs()<0.01);
                    assert!(same_rect(rect,expected), "layout report and paint disagree");
                    seen = true;
                }
                other => panic!("unexpected event during layout subscription: {other:?}"),
            }
        }
    }
    assert!(seen, "missing node-specific layout report");
}
fn patch_color(host: &mut HeadlessEmbed, scene: &Scene, ids: &IdMap) {
    let ops = [TreeOp::PatchProps { id: ids.local(BUTTON), patch: PropsPatch {
        fill: PropChange::Set(ColorSpec::Hex(color(scene))), ..Default::default()
    }}];
    host.runtime_mut().update_if(|state, tx| {
        tx.instant();
        state.apply_ops(&ops, tx).expect("instant patch")
    });
    host.frame(1./60.);
}
fn create_scene(key: &str, bg: &str) -> Scene {
    let mut scene = Scene::default();
    batch(&mut scene, json!([
        ["create",ROOT,"fragment","",""],
        ["create",BUTTON,"element","box",""],
        ["attr",BUTTON,"id",key],
        ["attr",BUTTON,"width",40],
        ["attr",BUTTON,"height",30],
        ["attr",BUTTON,"background",bg],
        ["insert",ROOT,BUTTON,null],
        ["event",ROOT,"click",true],
        ["event",BUTTON,"click",true]
    ]));
    scene
}
// R23: pinned-version Lab workaround. Match the numeric identity, not geometry or caller key.
// The memo key format is internal to this Rune revision, not a stable public contract.
fn mounted_path(host: &HeadlessEmbed, id: NodeId) -> String {
    let canonical = id.element_key();
    let memo = format!("embed:m:{}", id.0);
    let elements = host.runtime().elements();
    let mut paths = elements.iter().filter(|e| !e.exiting &&
        (e.key.as_deref() == Some(canonical.as_str()) ||
         e.key.as_deref() == Some(memo.as_str()))).map(|e| e.path.clone());
    let path = paths.next().expect("numeric identity must be mounted");
    assert!(paths.next().is_none(), "ambiguous mounted numeric identity");
    path
}
fn check_id_selector(host: &mut HeadlessEmbed, ids: &IdMap, expected: [f32; 4], public_key: &str) -> String {
    let local = ids.local(BUTTON);
    let path = mounted_path(host, local);
    let rect = host.runtime().presented(&path).expect("presented numeric selector").0;
    assert!(same_rect(rect, expected));
    assert!(host.drain_events().is_empty());
    host.runtime_mut().try_click(&path).expect("numeric selector click");
    let events = host.drain_events();
    assert_eq!(events, vec![EmbedEvent::Press { id: local, key: Some(public_key.into()) }]);
    match &events[0] {
        EmbedEvent::Press { id, .. } => assert_eq!(ids.original(*id), Some(BUTTON)),
        _ => unreachable!(),
    }
    path
}

fn main() {
    use cavetto_scene_mutation::WebSurfaces;
    const A:u64=(1u64<<32)|2;
    const B:u64=(2u64<<32)|2;
    fn provider(bg:&str)->Value { json!([
        ["create",1,"fragment","",""],["create",2,"element","box",""],
        ["attr",2,"id","button"],["attr",2,"width",40],["attr",2,"height",30],
        ["attr",2,"background",bg],["event",2,"click",true],["insert",1,2,null]
    ]) }
    fn key(id:u64)->String { format!("mounted-{id}") }
    fn tree(scene:&Scene,n:u64,ids:&mut IdMap)->TreeSpec {
        let node=scene.node(n).unwrap();
        let (kind,props)=if n==1 {
            (NodeKind::Col,NodeProps{w_full:true,h_full:true,..Default::default()})
        } else if n==2 || n==3 {
            (NodeKind::Col,NodeProps{w:Some(40.),h:Some(40.),..Default::default()})
        } else {
            (NodeKind::Box,NodeProps{
                w:Some(node.attrs["width"].as_f64().unwrap() as f32),
                h:Some(node.attrs["height"].as_f64().unwrap() as f32),
                fill:Some(ColorSpec::Hex(node.attrs["background"].as_str().unwrap().into())),
                on_press:scene.has_listener(n,"click"),..Default::default()
            })
        };
        let mut spec=TreeSpec::new(ids.intern(n),kind).props(props).key(key(n));
        for child in &node.children { spec=spec.child(tree(scene,*child,ids)); }
        spec
    }
    fn publish(host:&mut HeadlessEmbed,scene:&Scene,ids:&mut IdMap) {
        host.replace_tree(tree(scene,1,ids)).unwrap();
        for _ in 0..120 { host.frame(1./60.); }
        assert!(host.drain_events().is_empty(),"unexpected event on publication");
    }
    // Narrow incremental translator for fixed shell slots and two leaf controls.
    // Structural changes outside this fixture are deliberately unsupported.
    type Visible = BTreeMap<u64,(u64,String)>;
    fn visible(scene:&Scene)->Visible {
        [A,B].into_iter().filter_map(|id| scene.node(id).map(|n|
            (id,(n.parent.unwrap(),n.attrs["background"].as_str().unwrap().to_owned()))
        )).collect()
    }
    fn incremental(host:&mut HeadlessEmbed,scene:&Scene,ids:&mut IdMap,prior:&mut Visible)->usize {
        let next=visible(scene);
        let mut ops=Vec::new();
        for (&id,(parent,bg)) in prior.iter() {
            match next.get(&id) {
                None=>ops.push(TreeOp::Remove{id:ids.local(id),recursive:true}),
                Some((p,c))=>{
                    assert_eq!(parent,p,"fixture does not support reparenting");
                    if bg!=c {
                        ops.push(TreeOp::PatchProps{id:ids.local(id),patch:PropsPatch{
                            fill:PropChange::Set(ColorSpec::Hex(c.clone())),..Default::default()
                        }});
                    }
                }
            }
        }
        for (&id,(parent,bg)) in next.iter() {
            if !prior.contains_key(&id) {
                let local=ids.intern(id);
                let n=scene.node(id).unwrap();
                ops.push(TreeOp::Create{id:local,kind:NodeKind::Box,key:Some(key(id)),props:NodeProps{
                    w:Some(n.attrs["width"].as_f64().unwrap() as f32),
                    h:Some(n.attrs["height"].as_f64().unwrap() as f32),
                    fill:Some(ColorSpec::Hex(bg.clone())),
                    on_press:scene.has_listener(id,"click"),..Default::default()
                }});
                ops.push(TreeOp::InsertChild{parent:ids.local(*parent),child:local,index:None});
            }
        }
        if !ops.is_empty() {
            host.runtime_mut().update_if(|state,tx| {
                tx.instant();
                state.apply_ops(&ops,tx).expect("incremental mounted leaf publication")
            });
        }
        for _ in 0..4 { host.frame(1./60.); }
        assert!(host.drain_events().is_empty());
        *prior=next;
        ops.len()
    }
    fn matches(host:&HeadlessEmbed, color:[f32;4])->Vec<[f32;4]> {
        host.runtime().instances().iter().filter(|q|
            q.rect.iter().all(|v|v.is_finite()) &&
            (q.rect[2]-40.).abs()<0.01 && (q.rect[3]-30.).abs()<0.01 &&
            q.fill.iter().zip(color).all(|(a,b)|(*a-b).abs()<0.02)
        ).map(|q|q.rect).collect()
    }
    fn rect(host:&HeadlessEmbed,color:[f32;4])->[f32;4] {
        let got=matches(host,color);
        assert_eq!(got.len(),1,"expected one painted rectangle for {color:?}, got {got:?}");
        let r=got[0];
        assert!(r[0]>=0. && r[1]>=0. && r[0]+r[2]<=100.01 && r[1]+r[3]<=100.01);
        r
    }
    fn hit(host:&mut HeadlessEmbed,r:[f32;4])->(Vec<EmbedEvent>,[f32;2]) {
        assert!(host.drain_events().is_empty());
        let p=[r[0]+r[2]/2.,r[1]+r[3]/2.];
        host.pointer_move(p[0],p[1]); host.pointer_down(p[0],p[1]); host.pointer_up(p[0],p[1]);
        host.frame(1./60.);
        (host.drain_events(),p)
    }
    fn check_hit(host:&mut HeadlessEmbed,scene:&Scene,ids:&IdMap,r:[f32;4],want:u64) {
        let (ev,p)=hit(host,r);
        assert_eq!(ev,vec![EmbedEvent::Press{id:ids.local(want),key:Some(key(want))}]);
        let actual=match &ev[0] {EmbedEvent::Press{id,..}=>ids.original(*id).unwrap(),_=>unreachable!()};
        let mut seq=0;
        let chain=build_dispatch_chain(scene,actual,"click","surface-test",Some(p),None,None,None,None,1,&mut seq,Some(7),false,0);
        assert_eq!(chain.len(),1,"provider input escaped into shell");
        assert_eq!(chain[0].target_node_id,want);
        assert_eq!(chain[0].public_id.as_deref(),Some("button"));
        assert_eq!(chain[0].scene_revision,scene.revision());
    }
    let mut sources=WebSurfaces::default();
    let mut scene=Scene::default();
    let mut ids=IdMap::default();
    let mut host=HeadlessEmbed::new((100.,100.),Env::new(true,1.));
    let both=json!([{"slot":"left","surface":1},{"slot":"right","surface":2}]);
    let right=json!([{"slot":"right","surface":2}]);
    let shell=json!([
        ["create",1,"fragment","",""],["event",1,"click",true],
        ["create",2,"element","column",""],["attr",2,"id","left"],
        ["event",2,"click",true],["insert",1,2,null],
        ["create",3,"element","column",""],["attr",3,"id","right"],
        ["event",3,"click",true],["insert",1,3,null]
    ]);
    sources.commit(&mut scene,&json!({"mounts":both,"surfaces":[[shell],[provider("#0000ff")],[provider("#ff0000")]]})).unwrap();
    assert_eq!(scene.node(A).unwrap().parent,Some(2));
    assert_eq!(scene.node(B).unwrap().parent,Some(3));
    assert!(!scene.same_surface(A,B));
    assert!(scene.matches_surface_control(A,"button",scene.revision()));
    assert!(scene.matches_surface_control(B,"button",scene.revision()));
    assert_eq!(scene.resolve_surface_target(A,Some(B),None),None);
    publish(&mut host,&scene,&mut ids);
    let mut prior=visible(&scene);
    let mut op_counts=Vec::new();
    let ar=rect(&host,[0.,0.,1.,1.]);
    let br=rect(&host,[1.,0.,0.,1.]);
    assert!(ar[1]+ar[3]<=br[1]+0.01,"slots overlap or are out of order");
    assert_ne!(ids.local(A),ids.local(B));
    check_hit(&mut host,&scene,&ids,ar,A);
    check_hit(&mut host,&scene,&ids,br,B);
    let before=scene.snapshot().unwrap();
    let rev=scene.revision();
    let bad=json!({"mounts":[{"slot":"left","surface":1},{"slot":"right","surface":1}],
        "surfaces":[[],[[["attr",2,"background","#ffffff"]]],[]]});
    assert!(sources.commit(&mut scene,&bad).is_err());
    assert_eq!(scene.revision(),rev);
    assert_eq!(scene.snapshot().unwrap(),before);
    // Republish unchanged sources to detect private-state leakage after failed group.
    sources.commit(&mut scene,&json!({"mounts":both,"surfaces":[[],[],[]]})).unwrap();
    assert_eq!(scene.node(A).unwrap().attrs["background"],json!("#0000ff"));
    op_counts.push(incremental(&mut host,&scene,&mut ids,&mut prior));
    assert!(same_rect(rect(&host,[0.,0.,1.,1.]),ar));
    assert!(same_rect(rect(&host,[1.,0.,0.,1.]),br));
    check_hit(&mut host,&scene,&ids,ar,A);
    check_hit(&mut host,&scene,&ids,br,B);
    // Unmount A, while B remains present in the same fixed slot.
    sources.commit(&mut scene,&json!({"mounts":right,"surfaces":[[],[],[]]})).unwrap();
    assert!(scene.node(A).is_none());
    assert!(!scene.matches_surface_control(A,"button",scene.revision()));
    op_counts.push(incremental(&mut host,&scene,&mut ids,&mut prior));
    assert!(matches(&host,[0.,0.,1.,1.]).is_empty());
    assert!(hit(&mut host,ar).0.is_empty(),"unmounted control still hit");
    assert!(host.apply_ops(&[TreeOp::PatchProps{id:ids.local(A),patch:PropsPatch{
        fill:PropChange::Set(ColorSpec::Hex("#ffffff".into())),..Default::default()
    }}]).is_err(),"unmounted Rune node accepted stale patch");
    assert!(same_rect(rect(&host,[1.,0.,0.,1.]),br));
    check_hit(&mut host,&scene,&ids,br,B);
    // Update the hidden private provider, then remount without recreating its Scene.
    sources.commit(&mut scene,&json!({"mounts":right,"surfaces":[[],[[["attr",2,"background","#00ff00"]]],[]]})).unwrap();
    assert!(scene.node(A).is_none());
    op_counts.push(incremental(&mut host,&scene,&mut ids,&mut prior));
    assert!(matches(&host,[0.,1.,0.,1.]).is_empty());
    check_hit(&mut host,&scene,&ids,br,B);
    let old_a=ids.local(A);
    sources.commit(&mut scene,&json!({"mounts":both,"surfaces":[[],[],[]]})).unwrap();
    assert_eq!(scene.node(A).unwrap().attrs["background"],json!("#00ff00"));
    op_counts.push(incremental(&mut host,&scene,&mut ids,&mut prior));
    assert_eq!(ids.local(A),old_a);
    assert!(same_rect(rect(&host,[0.,1.,0.,1.]),ar));
    assert!(same_rect(rect(&host,[1.,0.,0.,1.]),br));
    check_hit(&mut host,&scene,&ids,ar,A);
    check_hit(&mut host,&scene,&ids,br,B);
    // Visible B-only mutation must not recreate A or change its drawing/input.
    sources.commit(&mut scene,&json!({"mounts":both,"surfaces":[[],[],[[["attr",2,"background","#ffffff"]]]]})).unwrap();
    op_counts.push(incremental(&mut host,&scene,&mut ids,&mut prior));
    assert!(same_rect(rect(&host,[0.,1.,0.,1.]),ar));
    assert!(same_rect(rect(&host,[1.,1.,1.,1.]),br));
    assert!(matches(&host,[1.,0.,0.,1.]).is_empty());
    check_hit(&mut host,&scene,&ids,ar,A);
    check_hit(&mut host,&scene,&ids,br,B);
    assert_eq!(op_counts,vec![0,1,0,2,1],"unexpected incremental operations");
    assert_eq!(host.dropped_events(),0);
    println!("{}",json!({"status":"pass","scope":"actual WebSurfaces grouped Scene publication with one initial full-tree replacement and bounded incremental Rune leaf operations; no VM, native present, general adapter, permission enforcement or GPUI pairing",
        "stages":{"initial_distinct_input":true,"failed_group_public_private_rollback":true,"unmount_old_hit_absent":true,"hidden_update_not_painted":true,"remount_state_and_identity":true,"survivor_geometry_input":true,"no_shell_bubble":true,"stale_patch_rejected":true,"visible_leaf_patch":true},
        "rect_a":ar,"rect_b":br,"scene_ids":[A,B],"rune_ids":[ids.local(A).0,ids.local(B).0],"dropped_events":0,"incremental_op_counts":op_counts,"initial_tree_replacements":1}));
}
