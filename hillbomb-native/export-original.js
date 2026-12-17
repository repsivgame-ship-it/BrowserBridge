// Build-time extraction from the original HILLBOMB scene, never used on Android.
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { buildCarModel } from './vehicle/models.js';
const isStandard=m=>m?.isMeshStandardMaterial||m?.isMeshBasicMaterial||m?.isMeshPhysicalMaterial;
const rootsAllowed=new Set(['terrain2','city','buildings','landmarks','props']);
export async function exportOriginalDistrict(scene,world,options={}){
  const center=options.center||world.spawn;
  const radius=options.radius||600;
  scene.updateMatrixWorld(true);
  const tiles=new Map();
  const tileSize=128;
  const outputFiles=[];
  const stats={sourceMeshes:0,triangles:0,instances:0,shaderMaterials:0,unsupported:0};
  const bounds=new THREE.Box3(), area=new THREE.Box3(new THREE.Vector3(center.x-radius,-1000,center.z-radius),new THREE.Vector3(center.x+radius,2000,center.z+radius));
  const transform=new THREE.Matrix4(),shift=new THREE.Matrix4().makeTranslation(-center.x,0,-center.z);
  const materialCache=new Map();
  function material(m,geo){
    if(!m)return new THREE.MeshStandardMaterial({color:0xffffff});
    if(materialCache.has(m))return materialCache.get(m);
    // glTF cannot serialize Three.js custom shader functions. Retain the original
    // vertex colors and exportable PBR maps. Count every nonportable material.
    const custom=!isStandard(m)||m.onBeforeCompile!==THREE.Material.prototype.onBeforeCompile;
    if(custom)stats.shaderMaterials++;
    if(!isStandard(m))stats.unsupported++;
    const p=new THREE.MeshStandardMaterial({name:m.name||'source-material',color:m.color?.clone?.()||new THREE.Color(0xffffff),roughness:m.roughness??0.85,metalness:m.metalness??0,vertexColors:!!geo.attributes.color,side:m.side,transparent:!!m.transparent,opacity:m.opacity??1,alphaTest:m.alphaTest||0});
    for(const k of ['map','normalMap','roughnessMap','metalnessMap','aoMap','emissiveMap']){
      const t=m[k];if(t?.image&&!t.isDataArrayTexture&&!t.isCompressedTexture&&!t.isData3DTexture&&!t.isRenderTargetTexture)p[k]=t;
    }
    if(m.emissive)p.emissive.copy(m.emissive);
    materialCache.set(m,p);return p;
  }
  // Godot 4.4 cannot import KHR_mesh_quantization. Decode source attributes
  // to their equivalent float values before glTF serialization, preserving
  // vertex positions, UVs, colors and normals without changing geometry.
  function portableGeometry(g){
    for(const key of ['position','normal','tangent','uv','uv1','color']){
      const a=g.getAttribute(key);if(!a)continue;
      if(a.array instanceof Float32Array&&!a.normalized&&!a.isInterleavedBufferAttribute)continue;
      const data=new Float32Array(a.count*a.itemSize);
      for(let i=0;i<a.count;i++){
        for(let k=0;k<a.itemSize;k++){
          data[i*a.itemSize+k]=a.getComponent?a.getComponent(i,k):[a.getX(i),a.itemSize>1?a.getY(i):0,a.itemSize>2?a.getZ(i):0,a.itemSize>3?a.getW(i):0][k];
        }
      }
      g.setAttribute(key,new THREE.BufferAttribute(data,a.itemSize,false));
    }
    return g;
  }
  function exportMesh(o){
    const g=o.geometry;if(!g?.attributes.position?.array?.length)return;
    try{bounds.setFromObject(o);if(!bounds.intersectsBox(area))return}catch{return}
    const clone=g.clone();
    for(const key of Object.keys(clone.attributes))if(!['position','normal','tangent','uv','uv1','color'].includes(key))clone.deleteAttribute(key);
    portableGeometry(clone);
    if(!clone.attributes.normal)clone.computeVertexNormals();
    const m=Array.isArray(o.material)?o.material.map(x=>material(x,clone)):material(o.material,clone);
    const n=o.isInstancedMesh?o.count:1;
    const tmp=new THREE.Matrix4();
    const localBounds=new THREE.Box3();
    if(!g.boundingBox)g.computeBoundingBox();
    for(let i=0;i<n;i++){
      if(o.isInstancedMesh){o.getMatrixAt(i,tmp);transform.multiplyMatrices(o.matrixWorld,tmp)}else transform.copy(o.matrixWorld);
      localBounds.copy(g.boundingBox).applyMatrix4(transform);
      if(!localBounds.intersectsBox(area))continue;
      const p=localBounds.getCenter(new THREE.Vector3());
      const tileKey=Math.floor((p.x-center.x)/tileSize)+','+Math.floor((p.z-center.z)/tileSize);
      if(!tiles.has(tileKey))tiles.set(tileKey,[]);
      const q=transform.clone().premultiply(shift);
      const b=new THREE.Mesh(clone,m);b.name=o.name||'original-mesh';b.matrix.copy(q);b.matrixAutoUpdate=false;
      if(o.isInstancedMesh&&o.instanceColor){const col=new THREE.Color();o.getColorAt(i,col);if(!Array.isArray(m)){b.material=m.clone();b.material.color.multiply(col)}}
      tiles.get(tileKey).push(b);stats.instances++;
      stats.triangles+=(g.index?g.index.count:g.attributes.position.count)/3;
    }
    stats.sourceMeshes++;
  }
  for(const root of scene.children)if(rootsAllowed.has(root.name))root.traverseVisible(o=>{if(o.isMesh)exportMesh(o)});
  if(stats.sourceMeshes<10||stats.triangles<1000)throw Error('Insufficient original city meshes: '+JSON.stringify(stats));
  // Export bounded batches of actual source meshes. No replacement geometry.
  async function saveBatch(items){
    const out=new THREE.Scene();
    for(const mesh of items)out.add(mesh);
    const binary=await new GLTFExporter().parseAsync(out,{binary:true,onlyVisible:true,maxTextureSize:1024});
    if(binary.byteLength>96*1024*1024){
      if(items.length===1)throw Error('One source mesh exceeds the native batch limit');
      const half=Math.floor(items.length/2);
      await saveBatch(items.slice(0,half));await saveBatch(items.slice(half));return;
    }
    const num=String(outputFiles.length).padStart(4,'0');
    await fetch('/native-city-'+num+'.glb',{method:'POST',body:binary}).then(r=>{if(!r.ok)throw Error('City batch upload '+r.status)});
    outputFiles.push('city-'+num+'.glb');
    console.log('NATIVE_TILE_EXPORTED',num,items.length,binary.byteLength);
    out.clear();
  }
  for(const [key,items] of tiles){
    let batch=[], bytes=0, seen=new Set();
    for(const mesh of items){
      const g=mesh.geometry;
      let size=0;
      if(!seen.has(g)){
        for(const a of Object.values(g.attributes))size+=a.array?.byteLength||0;
        size+=g.index?.array?.byteLength||0;
      }
      if(batch.length&&(batch.length>=512||bytes+size>32*1024*1024)){
        await saveBatch(batch);batch=[];bytes=0;seen=new Set();
        size=Object.values(g.attributes).reduce((n,a)=>n+(a.array?.byteLength||0),g.index?.array?.byteLength||0);
      }
      batch.push(mesh);seen.add(g);bytes+=size;
    }
    if(batch.length)await saveBatch(batch);
    console.log('NATIVE_TILE_COMPLETE',key);
  }
  if(!outputFiles.length)throw Error('No city tiles written');
  const car=buildCarModel('sedan',{hero:true,paint:0x305d77}).root;
  car.updateMatrixWorld(true);
  car.traverse(o=>{if(o.isMesh){o.geometry=portableGeometry(o.geometry.clone());o.material=Array.isArray(o.material)?o.material.map(m=>material(m,o.geometry)):material(o.material,o.geometry);}});
  const carBinary=await new GLTFExporter().parseAsync(car,{binary:true,onlyVisible:true,maxTextureSize:1024});
  await fetch('/native-car.glb',{method:'POST',body:carBinary}).then(r=>{if(!r.ok)throw Error('Car export failed '+r.status)});
  const result={stats,files:outputFiles,radius,center:{x:center.x,z:center.z},spawnY:world.groundAt(center.x,center.z,999),spawnYaw:center.yaw||0};
  await fetch('/native-export.json',{method:'POST',body:JSON.stringify(result)}).then(r=>{if(!r.ok)throw Error('metadata write failed')});
  return result;
}
