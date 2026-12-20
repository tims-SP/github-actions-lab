//! R19: actual Cavetto Scene/HostEvent + Rune public headless embedding.
//! Narrow Lab adapter: supported fixture subset only, no native host or JS runtime.
use cavetto_scene_mutation::{Scene, ui_backend::{UiHostState, build_dispatch_chain}};
use rune::Env;
use rune_embed::{ColorSpec, EmbedEvent, HeadlessEmbed, NodeId, NodeKind, NodeProps, PropChange, PropsPatch, TreeOp, TreeSpec};
use serde_json::{json, Value};

fn batch(scene: &mut Scene, v: Value) {
    scene.apply_batch(v.as_array().expect("batch array")).expect("valid scene batch");
}
fn id(n: u64) -> Result<NodeId, std::num::TryFromIntError> {
    u32::try_from(n).map(NodeId)
}
fn color(scene: &Scene) -> String {
    scene.node(2).unwrap().attrs["background"].as_str().unwrap().to_owned()
}
fn node_spec(scene: &Scene, n: u64) -> TreeSpec {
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
    let mut spec = TreeSpec::new(id(n).unwrap(), kind).props(props);
    if let Some(key) = node.attrs.get("id").and_then(Value::as_str) { spec = spec.key(key); }
    for child in &node.children { spec = spec.child(node_spec(scene, *child)); }
    spec
}
fn assert_frame(host: &HeadlessEmbed, expected: [f32; 4]) {
    let rect = host.node_rect(NodeId(2)).expect("visible button");
    assert!((rect[2]-40.).abs()<0.01 && (rect[3]-30.).abs()<0.01, "rect {rect:?}");
    assert!(host.runtime().instances().iter().any(|q| {
        q.rect.iter().zip(rect).all(|(a,b)|(*a-b).abs()<0.01)
        && q.fill.iter().zip(expected).all(|(a,b)|(*a-b).abs()<0.02)
    }), "expected actual draw-list geometry and color {expected:?}");
}
fn patch_color(host: &mut HeadlessEmbed, scene: &Scene) {
    let ops = [TreeOp::PatchProps { id: NodeId(2), patch: PropsPatch {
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
        ["create",1,"fragment","",""],
        ["create",2,"element","box",""],
        ["attr",2,"id",key],
        ["attr",2,"width",40],
        ["attr",2,"height",30],
        ["attr",2,"background",bg],
        ["insert",1,2,null],
        ["event",1,"click",true],
        ["event",2,"click",true]
    ]));
    scene
}
fn main() {
    // Independent app-local ID spaces. Reject truncation; production mapping is out of scope.
    assert!(id(u64::from(u32::MAX)+1).is_err());
    let mut a = create_scene("a-button","#0000ff");
    let b = create_scene("b-button","#00ff00");
    let mut ha = HeadlessEmbed::new((100.,100.),Env::new(true,1.));
    let mut hb = HeadlessEmbed::new((100.,100.),Env::new(true,1.));
    ha.replace_tree(node_spec(&a,a.root_id().unwrap())).unwrap();
    hb.replace_tree(node_spec(&b,b.root_id().unwrap())).unwrap();
    ha.frame(0.); hb.frame(0.);
    assert_frame(&ha,[0.,0.,1.,1.]); assert_frame(&hb,[0.,1.,0.,1.]);
    println!("PASS initial scene translation and independent draw lists");

    let mut shared = UiHostState::default();
    shared.scene = a.clone();
    shared.generation = 7;
    shared.painted_generation = 7;
    shared.painted_scene_rev = a.revision();
    shared.painted_scene = Some(a.clone());
    shared.frame_seq = 1;
    // Native Rune headless hit-testing; no synthesized EmbedEvent.
    ha.click_node(NodeId(2));
    let events = ha.drain_events();
    assert_eq!(events,vec![EmbedEvent::Press{id:NodeId(2),key:Some("a-button".into())}]);
    assert!(hb.drain_events().is_empty());
    let visible = shared.painted_input_scene(7,true).unwrap();
    let rect = ha.node_rect(NodeId(2)).unwrap();
    let mut seq = 0;
    let chain = build_dispatch_chain(&visible,2,"click","a",Some([rect[0]+rect[2]/2.,rect[1]+rect[3]/2.]),None,None,None,None,1,&mut seq,Some(7),false,0);
    assert_eq!(chain.len(),2);
    assert_eq!(chain[0].target_node_id,2);
    assert_eq!(chain[0].public_id.as_deref(),Some("a-button"));
    assert_eq!(chain[1].target_node_id,1);
    assert!(chain.iter().all(|e| e.scene_revision==a.revision() && e.window_id=="a"));
    assert!(shared.painted_input_scene(8,true).is_err());
    println!("PASS Rune hit event -> actual Cavetto target/bubble HostEvent; generation rejection");

    // A test callback represents the application response; no SpiderMonkey is linked.
    let prior = a.clone();
    batch(&mut a,json!([["attr",2,"background","#ff0000"]]));
    shared.scene = a.clone();
    assert!(shared.painted_input_scene(7,true).is_err());
    patch_color(&mut ha,&a);
    assert_frame(&ha,[1.,0.,0.,1.]); assert_frame(&hb,[0.,1.,0.,1.]);
    assert_eq!(color(&prior),"#0000ff");
    shared.painted_scene = Some(a.clone());
    shared.painted_scene_rev = a.revision();
    shared.frame_seq += 1;
    assert!(shared.painted_input_scene(7,true).unwrap().same_snapshot(&a));
    println!("PASS Scene commit -> immediate Rune patch; pending revision rejects input; surface B unchanged");

    let before = a.clone();
    let malformed = json!([["attr",2,"background","#ffffff"],["insert",999,2,null]]);
    assert!(a.apply_batch(malformed.as_array().unwrap()).is_err());
    assert!(a.same_snapshot(&before));
    assert_frame(&ha,[1.,0.,0.,1.]);
    assert_eq!(ha.dropped_events(),0);
    assert_eq!(hb.dropped_events(),0);
    println!("PASS actual Scene atomic rollback and checked ID conversion");
    println!("{}",json!({"status":"pass","scope":"headless fixture, actual Cavetto Scene and HostEvent, Rune draw-list and hit test, two independent local hosts; no production integration, GPUI pairing, physical GPU or JS runtime","assertion_groups":4}));
}
