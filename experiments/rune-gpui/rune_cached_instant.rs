// Public EmbedState::apply_ops inside Runtime::update_if with explicit Tx::instant.
// R6 convenience HeadlessEmbed::apply_ops default-motion path is retained unchanged.
// Geometry and color assertions inspect actual emitted primitives, not just store values.
use rune::Env;
use rune_embed::{ColorSpec,HeadlessEmbed,Limits,NodeId,NodeKind,NodeProps,PropChange,PropsPatch,TreeOp,TreeSpec};
use std::time::Instant;
fn leaf(i:usize)->NodeId {NodeId((i+2) as u32)}
fn main(){
    let args:Vec<String>=std::env::args().collect();
    let n:usize=args[1].parse().unwrap();
    let changed=match args[2].as_str(){"single"=>1,"all"=>n,p=>(n*p.parse::<usize>().unwrap()/100).max(1)};
    let runs:usize=args[3].parse().unwrap();
    let columns=(n as f64).sqrt().ceil() as usize;
    let rows=n.div_ceil(columns);
    let start=Instant::now();
    let mut host=HeadlessEmbed::with_limits((800.,800.),Env::new(true,1.),Limits{max_nodes:n+rows+1,max_ops_per_patch:n.max(100000),..Default::default()});
    // This benchmark specifies immediate updates, not implicit spring transitions.
    // Keep the default-motion R4 failure as evidence; test animation separately.
    // Do not depend on OS accessibility preference to select immediate transactions.
    let mut root=TreeSpec::new(NodeId(1),NodeKind::Col).props(NodeProps{w_full:true,h_full:true,..Default::default()});
    for r in 0..rows{
        let mut row=TreeSpec::new(NodeId((n+2+r) as u32),NodeKind::Row).props(NodeProps{h:Some(2.),shrink:Some(0.),..Default::default()});
        for i in r*columns..((r+1)*columns).min(n){
            row=row.child(TreeSpec::new(leaf(i),NodeKind::Box).props(NodeProps{w:Some(2.),h:Some(2.),shrink:Some(0.),fill:Some(ColorSpec::Hex("#0000ff".into())),..Default::default()}));
        }
        root=root.child(row);
    }
    host.replace_tree(root).unwrap();
    host.frame(0.);
    let init=start.elapsed().as_secs_f64()*1000.;
    let check=|host:&HeadlessEmbed,on:bool|{
        let instances=host.runtime().instances();
        let mut seen=vec![false;n];
        for q in instances{
            let [x,y,w,h]=q.rect;
            if (w-2.).abs()>0.01 || (h-2.).abs()>0.01{continue}
            assert!((x/2.-(x/2.).round()).abs()<0.01 && (y/2.-(y/2.).round()).abs()<0.01 && x>=0. && y>=0.);
            let col=(x/2.).round() as usize;let row=(y/2.).round() as usize;
            assert!(col<columns);
            let i=row*columns+col;
            assert!(i<n && !seen[i],"duplicate or out of range cell {i}");
            let expected=if on && i<changed{[1.,0.,0.,1.]}else{[0.,0.,1.,1.]};
            assert!(q.fill.iter().zip(expected).all(|(a,b)|(*a-b).abs()<0.02),"wrong color at {i}: {:?}",q.fill);
            seen[i]=true;
        }
        assert!(seen.iter().all(|x|*x),"missing cells");
        instances.len()
    };
    eprintln!("initial geometry/color check");
    check(&host,false);
    let warm=if n==100000{1}else{3};
    for i in 0..(runs+warm){
        let on=i%2==0;
        let t=Instant::now();
        let color=if on{"#ff0000"}else{"#0000ff"};
        let ops=(0..changed).map(|i|TreeOp::PatchProps{id:leaf(i),patch:PropsPatch{fill:PropChange::Set(ColorSpec::Hex(color.into())),..Default::default()}}).collect::<Vec<_>>();
        host.runtime_mut().update_if(|state, tx| {
            tx.instant();
            state.apply_ops(&ops, tx).expect("apply instant patch")
        });
        // Preserve the original timed path. On the first update, diagnose store and frame
        // separately, without substituting a workaround into the timed sample.
        if i==0 {
            eprintln!("store fill after patch: {:?}; subtree version: {:?}",host.store().props_of(leaf(0)).map(|p| &p.fill),host.store().subtree_version(leaf(0)));
        }
        host.frame(1./60.);
        let ms=t.elapsed().as_secs_f64()*1000.;
        if i==0 {
            let p=host.store().props_of(leaf(0)).expect("leaf exists");
            assert_eq!(p.fill,Some(ColorSpec::Hex(color.into())),"store patch did not take effect");
            eprintln!("first-frame instance color: {:?}",host.runtime().instances().first().map(|q|q.fill));
            // Diagnose whether more frames or explicit public invalidation change output.
            // If original frame was wrong, fail the benchmark regardless of diagnostic outcome.
            let initial=std::panic::catch_unwind(std::panic::AssertUnwindSafe(||check(&host,on)));
            if initial.is_err() {
                for _ in 0..60 {host.frame(1./60.);}
                let settled=std::panic::catch_unwind(std::panic::AssertUnwindSafe(||check(&host,on))).is_ok();
                host.runtime_mut().invalidate();
                host.frame(1./60.);
                let invalidated=std::panic::catch_unwind(std::panic::AssertUnwindSafe(||check(&host,on))).is_ok();
                eprintln!("DIAGNOSTIC settled={settled} explicit_invalidate={invalidated}");
                panic!("first-frame correctness failed; diagnostic recovery is not a benchmark pass");
            }
        }
        check(&host,on);
        if i>=warm{println!("{{\"frame_ms\":{ms}}}");}
    }
    let last=check(&host,(runs+warm-1)%2==0);
    println!("{{\"init_ms\":{init},\"primitives\":{last},\"nodes\":{n},\"correctness\":\"geometry_and_color\"}}");
}
