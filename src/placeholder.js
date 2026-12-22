import * as T from 'three'

/**
 * A stand-in for a set piece that does not belong on this road.
 *
 * The alternative was returning null from the guarded loaders, which pushes a
 * null check into every consumer -- the renderer alone does
 * `basin.root.add(forte.root,wings.root,porto.root)` and
 * `scene.add(observatory.root,timing.root)` on one line each. A null object
 * keeps all of that working and adds nothing to the scene.
 *
 * The proxy answers any unknown property with a no-op, because these pieces
 * are driven every frame by code we have not read and do not want to edit
 * yet. It is a scaffold while the real ones are rebuilt from OSM, not a
 * design -- anything still asking a lighthouse to update itself after that
 * work is done is a bug worth seeing.
 */
export function emptyPiece(name='placeholder'){
  const root=new T.Group()
  root.name='absent: '+name
  // Hidden, and that is the whole point of it. The root is a real Group so
  // that `basin.root.add(forte.root,wings.root,porto.root)` keeps working --
  // which means the fort, the terraces and the harbour were being parented
  // into it and drawn. Every surveyed road was driving across the harbour:
  // that is the water under the car at Deoghar, in the middle of a town.
  root.visible=false
  const base={root,group:root,object:root,visible:false,count:0,length:0}
  // Callable AND iterable, and every property of it is the same thing again.
  // Consumers do all of these to a set piece -- call `piece.update(dt)`,
  // destructure `const [a,b]=piece.spans`, read `piece.spans.length` -- and
  // each shortcut I tried satisfied one and broke another. A function cannot
  // carry a writable `length`, so this is a proxy rather than an assignment.
  const noop=new Proxy(function(){},{
    get(target,key){
      if(key===Symbol.iterator)return function*(){}
      if(key===Symbol.toPrimitive)return()=>0
      if(key===Symbol.toStringTag)return'Absent'
      if(key==='length')return 0
      if(key==='map'||key==='filter'||key==='slice'||key==='concat')return()=>[]
      if(key==='forEach')return()=>{}
      if(key==='then')return undefined
      if(typeof key==='symbol')return undefined
      return noop
    },
    apply(){return noop},
  })

  return new Proxy(base,{
    get(target,key){
      if(key in target)return target[key]
      // Promise.all probes `then`; answering with a function makes it hang.
      if(key==='then'||key==='Symbol(Symbol.toPrimitive)')return undefined
      if(key===Symbol.iterator)return function*(){}
      if(key===Symbol.toPrimitive)return()=>0
      if(key===Symbol.toStringTag)return'Absent'
      if(typeof key==='symbol')return undefined
      return noop
    },
    has(){return true},
  })
}
