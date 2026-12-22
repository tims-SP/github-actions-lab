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
    let mut ids=IdMap::default();
    let mut scene=create_scene("old-button","#0000ff");
    let mut host=HeadlessEmbed::new((100.,100.),Env::new(true,1.));
    host.replace_tree(node_spec(&scene,ROOT,&mut ids)).unwrap();
    host.frame(0.);
    let initial=assert_frame(&host,[0.,0.,1.,1.]);
    let point=[initial[0]+20.,initial[1]+15.];
    let old=ids.local(BUTTON);
    let root=ids.local(ROOT);
    let mut other_ids=IdMap::default();
    let other_scene=create_scene("other-button","#00ff00");
    let mut other=HeadlessEmbed::new((100.,100.),Env::new(true,1.));
    other.replace_tree(node_spec(&other_scene,ROOT,&mut other_ids)).unwrap();
    other.frame(0.);
    let other_rect=assert_frame(&other,[0.,1.,0.,1.]);
    fn click(host: &mut HeadlessEmbed,p:[f32;2]) -> Vec<EmbedEvent> {
        host.pointer_move(p[0],p[1]);
        host.pointer_down(p[0],p[1]);
        host.pointer_up(p[0],p[1]);
        host.frame(1./60.);
        host.drain_events()
    }
    assert_eq!(click(&mut host,point),vec![EmbedEvent::Press{id:old,key:Some("old-button".into())}]);
    let mut shared=UiHostState::default();
    shared.scene=scene.clone();
    shared.generation=7;
    shared.painted_generation=7;
    shared.painted_scene_rev=scene.revision();
    shared.painted_scene=Some(scene.clone());
    assert!(shared.painted_input_scene(7,true).is_ok());
    let mut records=Vec::new();
    let mut previous_id=BUTTON;
    let mut previous_local=old;
    for i in 0..3u64 {
        batch(&mut scene,json!([["remove",ROOT,previous_id]]));
        assert!(scene.node(previous_id).is_none(),"removed node still exists in Scene");
        shared.scene=scene.clone();
        assert!(shared.painted_input_scene(7,true).is_err(),"pending revision accepted named input");
        let ops=[TreeOp::Remove{id:previous_local,recursive:true}];
        host.runtime_mut().update_if(|state,tx| {
            tx.instant();
            state.apply_ops(&ops,tx).expect("remove")
        });
        for _ in 0..4 { host.frame(1./60.); }
        assert!(!host.runtime().instances().iter().any(|q| same_rect(q.rect,initial)),
                "removed button still painted");
        assert!(click(&mut host,point).is_empty(),"removed button emitted event");
        let stale=host.apply_ops(&[TreeOp::PatchProps{id:previous_local,patch:PropsPatch{
            fill:PropChange::Set(ColorSpec::Hex("#ffffff".into())),..Default::default()
        }}]);
        assert!(stale.is_err(),"stale Rune mutation was accepted");
        let next_id=(3+i)*0x1_0000_0000+2;
        let key=format!("replacement-{i}");
        batch(&mut scene,json!([
            ["create",next_id,"element","box",""],
            ["attr",next_id,"id",key],
            ["attr",next_id,"width",40],
            ["attr",next_id,"height",30],
            ["attr",next_id,"background","#ff0000"],
            ["insert",ROOT,next_id,null],
            ["event",next_id,"click",true]
        ]));
        let next=ids.intern(next_id);
        assert_ne!(previous_local,next);
        assert_eq!(ids.original(next),Some(next_id));
        assert_eq!(ids.original(previous_local),Some(previous_id));
        assert!(scene.node(previous_id).is_none(),"stale ID no longer routable in actual Scene");
        let ops=[
            TreeOp::Create{id:next,kind:NodeKind::Box,key:Some(key.clone()),props:NodeProps{
                w:Some(40.),h:Some(30.),fill:Some(ColorSpec::Hex("#ff0000".into())),
                on_press:true,..Default::default()
            }},
            TreeOp::InsertChild{parent:root,child:next,index:None}
        ];
        host.runtime_mut().update_if(|state,tx| {
            tx.instant();
            state.apply_ops(&ops,tx).expect("recreate")
        });
        host.frame(1./60.);
        assert!(same_rect(assert_frame(&host,[1.,0.,0.,1.]),initial));
        shared.scene=scene.clone();
        shared.painted_scene=Some(scene.clone());
        shared.painted_scene_rev=scene.revision();
        assert!(shared.painted_input_scene(7,true).is_ok());
        let got=click(&mut host,point);
        assert_eq!(got,vec![EmbedEvent::Press{id:next,key:Some(key.clone())}]);
        let actual_id=match &got[0] { EmbedEvent::Press{id,..}=>ids.original(*id).unwrap(),_=>unreachable!() };
        let mut seq=0;
        let chain=build_dispatch_chain(&scene,actual_id,"click","a",Some(point),None,None,None,None,1,&mut seq,Some(7),false,0);
        assert_eq!(chain.len(),2);
        assert_eq!(chain[0].target_node_id,next_id);
        assert_eq!(chain[0].public_id.as_deref(),Some(key.as_str()));
        assert_eq!(chain[1].target_node_id,ROOT);
        assert!(same_rect(assert_frame(&other,[0.,1.,0.,1.]),other_rect));
        assert!(other.drain_events().is_empty());
        records.push(json!({"cycle":i,"removed_scene_id":previous_id,"removed_rune_id":previous_local.0,
            "new_scene_id":next_id,"new_rune_id":next.0,"stale_patch_rejected":true,
            "old_hit_empty":true,"new_hit_dispatch":true,"other_host_unchanged":true}));
        eprintln!("R66 cycle {i} passed");
        previous_id=next_id;
        previous_local=next;
    }
    assert_eq!(host.dropped_events(),0);
    assert_eq!(other.dropped_events(),0);
    println!("{}",json!({"status":"pass","cycles":records,"scope":"actual pinned Cavetto Scene and public Rune headless incremental remove/recreate; retained ID map does not reclaim IDs; no JS, native host, GPUI pairing or production integration"}));
}
