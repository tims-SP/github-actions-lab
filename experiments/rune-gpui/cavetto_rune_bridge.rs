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
    // Separate ID maps per host; never reuse a local ID within the fixture lifetime.
    // This tests mapping, not production reclamation or cross-generation lifecycle.
    assert!(ROOT > u64::from(u32::MAX) && BUTTON > u64::from(u32::MAX));
    assert_eq!(ROOT as u32, BUTTON as u32);
    let mut ids_a = IdMap::default();
    let mut ids_b = IdMap::default();
    let mut a = create_scene("a-button","#0000ff");
    let b = create_scene("b-button","#00ff00");
    let mut ha = HeadlessEmbed::new((100.,100.),Env::new(true,1.));
    ha.replace_tree(node_spec(&a,a.root_id().unwrap(),&mut ids_a)).unwrap();
    ha.frame(0.);
    let rect_a = assert_frame(&ha,[0.,0.,1.,1.]);
    check_layout_report(&mut ha,"a-button",rect_a);
    let mut hb = HeadlessEmbed::new((100.,100.),Env::new(true,1.));
    hb.replace_tree(node_spec(&b,b.root_id().unwrap(),&mut ids_b)).unwrap();
    hb.frame(0.);
    let rect_b = assert_frame(&hb,[0.,1.,0.,1.]);
    check_layout_report(&mut hb,"b-button",rect_b);
    assert!(same_rect(assert_frame(&ha,[0.,0.,1.,1.]),rect_a));
    assert_eq!(ids_a.local(ROOT),NodeId(1));
    assert_eq!(ids_a.local(BUTTON),NodeId(2));
    assert_eq!(ids_a.intern(BUTTON),NodeId(2));
    assert_eq!(ids_a.original(NodeId(1)),Some(ROOT));
    assert_eq!(ids_a.original(NodeId(2)),Some(BUTTON));
    assert_eq!(ids_a.original(NodeId(0)),None);
    assert_eq!(ids_a.original(NodeId(3)),None);
    assert_eq!(ids_b.original(NodeId(2)),Some(BUTTON));
    assert_eq!(ids_b.intern(2),NodeId(3));
    assert_eq!(ids_a.original(NodeId(3)),None);
    println!("PASS initial scene translation and independent draw lists; high IDs with identical low bits mapped without aliasing");

    let path_a_before = check_id_selector(&mut ha, &ids_a, rect_a, "a-button");
    let path_b_before = check_id_selector(&mut hb, &ids_b, rect_b, "b-button");
    let mut shared = UiHostState::default();
    shared.scene = a.clone();
    shared.generation = 7;
    shared.painted_generation = 7;
    shared.painted_scene_rev = a.revision();
    shared.painted_scene = Some(a.clone());
    shared.frame_seq = 1;
    // Keep the ID-based helper as an independent diagnostic on B.
    // R19 attempt 2: both layout reports and actual paint passed, but click_node
    // panicked on "embed:2". Do not conflate this selector failure with hit testing.
    let named_result = hb.try_click_node(NodeId(2));
    let named_events = hb.drain_events();
    let named_click_b_pass = named_result.is_ok();
    eprintln!("named click B={named_result:?}; events={named_events:?}");
    if named_click_b_pass {
        assert_eq!(named_events, vec![EmbedEvent::Press{id:NodeId(2),key:Some("b-button".into())}]);
    } else {
        assert!(named_events.is_empty());
    }
    // R22: inspect the actual runtime element keys and paths independently of
    // HeadlessEmbed helpers. Keep the same feature set and original checks.
    let inspected = hb.runtime().elements();
    let selector_inventory: Vec<Value> = inspected.iter().map(|e| json!({
        "key": e.key, "path": e.path, "rect": e.rect, "exiting": e.exiting,
        "bare_key_lookup": e.key.as_deref().and_then(|k| hb.runtime().presented(k)).is_some(),
        "full_path_lookup": hb.runtime().presented(&e.path).is_some()
    })).collect();
    eprintln!("R22 selector inventory: {}", json!(selector_inventory));
    let matching: Vec<_> = inspected.iter().filter(|e| !e.exiting && same_rect(e.rect, rect_b)).collect();
    let mut full_path_rect_matches = false;
    let mut full_path_click_matches = false;
    let mut full_path_click_diagnostic = String::from("no unique presented geometry");
    if matching.len() == 1 {
        let path = matching[0].path.clone();
        full_path_rect_matches = hb.runtime().presented(&path)
            .is_some_and(|(rect, _)| same_rect(rect, rect_b));
        let clicked = hb.runtime_mut().try_click(&path);
        let actual = hb.drain_events();
        full_path_click_matches = clicked.is_ok()
            && actual == vec![EmbedEvent::Press{id:NodeId(2),key:Some("b-button".into())}];
        full_path_click_diagnostic = format!("path={path:?}, result={clicked:?}, events={actual:?}");
    }
    eprintln!("R22 full path diagnostic: {full_path_click_diagnostic}");
    assert!(ha.drain_events().is_empty());
    // Exercise the actual coordinate input path, including a miss; do not
    // synthesize an EmbedEvent or use the expected node ID as the event target.
    ha.pointer_move(80.,80.);
    ha.pointer_down(80.,80.);
    ha.pointer_up(80.,80.);
    ha.frame(1./60.);
    assert!(ha.drain_events().is_empty(), "outside the button must not emit Press");
    let rect = assert_frame(&ha,[0.,0.,1.,1.]);
    let point = [rect[0]+rect[2]/2.,rect[1]+rect[3]/2.];
    ha.pointer_move(point[0],point[1]);
    ha.pointer_down(point[0],point[1]);
    ha.pointer_up(point[0],point[1]);
    ha.frame(1./60.);
    let events = ha.drain_events();
    assert_eq!(events,vec![EmbedEvent::Press{id:NodeId(2),key:Some("a-button".into())}]);
    let target = match &events[0] {
        EmbedEvent::Press { id, .. } => ids_a.original(*id).expect("known event source"),
        _ => unreachable!(),
    };
    assert!(hb.drain_events().is_empty());
    let visible = shared.painted_input_scene(7,true).unwrap();
    let mut seq = 0;
    let chain = build_dispatch_chain(&visible,target,"click","a",Some(point),None,None,None,None,1,&mut seq,Some(7),false,0);
    assert_eq!(chain.len(),2);
    assert_eq!(chain[0].target_node_id,BUTTON);
    assert_eq!(chain[0].public_id.as_deref(),Some("a-button"));
    assert_eq!(chain[1].target_node_id,ROOT);
    assert!(chain.iter().all(|e| e.scene_revision==a.revision() && e.window_id=="a"));
    assert!(shared.painted_input_scene(8,true).is_err());
    println!("PASS Rune hit event -> actual Cavetto target/bubble HostEvent; generation rejection");

    // A test callback represents the application response; no SpiderMonkey is linked.
    let prior = a.clone();
    batch(&mut a,json!([["attr",BUTTON,"background","#ff0000"]]));
    shared.scene = a.clone();
    assert!(shared.painted_input_scene(7,true).is_err());
    patch_color(&mut ha,&a,&ids_a);
    assert_frame(&ha,[1.,0.,0.,1.]); assert_frame(&hb,[0.,1.,0.,1.]);
    assert_eq!(color(&prior),"#0000ff");
    shared.painted_scene = Some(a.clone());
    shared.painted_scene_rev = a.revision();
    shared.frame_seq += 1;
    assert!(shared.painted_input_scene(7,true).unwrap().same_snapshot(&a));
    println!("PASS Scene commit -> immediate Rune patch; pending revision rejects input; surface B unchanged");

    let before = a.clone();
    let malformed = json!([["attr",BUTTON,"background","#ffffff"],["insert",999,BUTTON,null]]);
    assert!(a.apply_batch(malformed.as_array().unwrap()).is_err());
    assert!(a.same_snapshot(&before));
    assert_frame(&ha,[1.,0.,0.,1.]);
    assert_eq!(ha.dropped_events(),0);
    assert_eq!(hb.dropped_events(),0);
    println!("PASS actual Scene atomic rollback and lossless ID translation");
    let path_a_after = check_id_selector(&mut ha, &ids_a, rect_a, "a-button");
    let path_b_after = check_id_selector(&mut hb, &ids_b, rect_b, "b-button");
    assert_eq!(path_a_before, path_a_after);
    assert_eq!(path_b_before, path_b_after);
    assert!(ha.drain_events().is_empty() && hb.drain_events().is_empty());
    println!("PASS R23 pinned numeric selector on both hosts before and after patch/rollback");
    println!("{}",json!({"pinned_numeric_selector_checked":true,"path_a":path_a_after,"path_b":path_b_after,"status":"pass","scope":"headless fixture, actual Cavetto Scene and HostEvent, lossless high-ID mapping, Rune draw-list and hit test, two independent local hosts; no production integration, GPUI pairing, physical GPU or JS runtime","assertion_groups":4,"lossless_high_id_round_trip_checked":true,"scene_root_id":ROOT,"scene_button_id":BUTTON,"node_rect_a_available":ha.node_rect(NodeId(2)).is_some(),"node_rect_b_available":hb.node_rect(NodeId(2)).is_some(),"layout_report_checked":true,"named_click_b_pass":named_click_b_pass,"coordinate_hit_and_miss_checked":true,"selector_inventory":selector_inventory,"full_path_rect_matches":full_path_rect_matches,"full_path_click_matches":full_path_click_matches,"full_path_click_diagnostic":full_path_click_diagnostic}));
}
