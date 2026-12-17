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
  const out=new THREE.Scene();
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
  function exportMesh(o){
    const g=o.geometry;if(!g?.attributes.position?.array?.length)return;
    try{bounds.setFromObject(o);if(!bounds.intersectsBox(area))return}catch{return}
    const clone=g.clone();
    for(const key of Object.keys(clone.attributes))if(!['position','normal','tangent','uv','uv1','color'].includes(key))clone.deleteAttribute(key);
    if(!clone.attributes.normal)clone.computeVertexNormals();
    const m=Array.isArray(o.material)?o.material.map(x=>material(x,clone)):material(o.material,clone);
    const n=o.isInstancedMesh?o.count:1;
    const tmp=new THREE.Matrix4();
    for(let i=0;i<n;i++){
      if(o.isInstancedMesh){o.getMatrixAt(i,tmp);transform.multiplyMatrices(o.matrixWorld,tmp)}else transform.copy(o.matrixWorld);
      const q=transform.clone().premultiply(shift);
      const b=new THREE.Mesh(clone,m);b.name=o.name||'original-mesh';b.matrix.copy(q);b.matrixAutoUpdate=false;
      if(o.isInstancedMesh&&o.instanceColor){const col=new THREE.Color();o.getColorAt(i,col);if(!Array.isArray(m)){b.material=m.clone();b.material.color.multiply(col)}}
      out.add(b);stats.instances++;
    }
    stats.sourceMeshes++;stats.triangles+=(g.index?g.index.count:g.attributes.position.count)/3*n;
  }
  for(const root of scene.children)if(rootsAllowed.has(root.name))root.traverseVisible(o=>{if(o.isMesh)exportMesh(o)});
  if(stats.sourceMeshes<10||stats.triangles<1000)throw Error('Insufficient original city meshes: '+JSON.stringify(stats));
  const binary=await new GLTFExporter().parseAsync(out,{binary:true,onlyVisible:true,maxTextureSize:1024});
  const car=buildCarModel('sedan',{hero:true,paint:0x305d77}).root;
  car.updateMatrixWorld(true);
  car.traverse(o=>{if(o.isMesh){o.material=Array.isArray(o.material)?o.material.map(m=>material(m,o.geometry)):material(o.material,o.geometry);}});
  const carBinary=await new GLTFExporter().parseAsync(car,{binary:true,onlyVisible:true,maxTextureSize:1024});
  await fetch('/native-car.glb',{method:'POST',body:carBinary}).then(r=>{if(!r.ok)throw Error('Car export failed '+r.status)});
  const result={stats,center:{x:center.x,z:center.z},spawnY:world.groundAt(center.x,center.z,999)};
  await fetch('/native-export.glb',{method:'POST',body:binary}).then(r=>{if(!r.ok)throw Error('GLB write failed '+r.status)});
  await fetch('/native-export.json',{method:'POST',body:JSON.stringify(result)}).then(r=>{if(!r.ok)throw Error('metadata write failed')});
  return result;
}
