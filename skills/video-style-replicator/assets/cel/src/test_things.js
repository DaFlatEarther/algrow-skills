// a capsule figure with a bending arm (skinned), a ball, a hard box: the outline is judged on these three
import * as THREE from 'three';
export const things = {
  test_figure(G) {
    const group = new THREE.Group(), skin = G.fig('#f3f3f3', { shade: '#bdbdbd' }), red = G.fig('#737373'), blue = G.fig('#313131', { shade: '#1e1e1e' }), egg = new THREE.SphereGeometry(.25, 48, 36); egg.scale(1, 1.05, 1);
    group.add(G.mesh(egg, skin, [0, 1.42, 0]), G.mesh(new THREE.CapsuleGeometry(.06, .2, 6, 20), skin, [0, 1.13, 0]), G.mesh(new THREE.CapsuleGeometry(.17, .34, 10, 32), red, [0, .87, 0])); for (const s of [-1, 1]) group.add(G.mesh(new THREE.CapsuleGeometry(.075, .5, 8, 20), blue, [s * .1, .36, 0]), G.mesh(new THREE.SphereGeometry(.034, 14, 10), G.ink({ unlit: true, color: '#171717' }), [s * .085, 1.44, .232]));
    // the arm hangs down from the shoulder (y 0 .. -.6), elbow at -.3
    const geo = new THREE.CapsuleGeometry(.05, .56, 8, 20, 1), len = new THREE.CylinderGeometry(.05, .05, .56, 20, 28, false); const g = len; g.translate(0, -.3, 0); const P = g.attributes.position, si = [], sw = []; for (let i = 0; i < P.count; i++) { const k = Math.min(1, Math.max(0, (-P.getY(i) - .22) / .16)); si.push(0, 1, 0, 0); sw.push(1 - k, k, 0, 0); } g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(si, 4)); g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(sw, 4)); geo.dispose();
    const b0 = new THREE.Bone(), b1 = new THREE.Bone(); b1.position.y = -.3; b0.add(b1); const arm = new THREE.SkinnedMesh(g, skin); arm.add(b0); arm.bind(new THREE.Skeleton([b0, b1])); arm.position.set(.2, 1.06, .02); group.add(arm);
    return { group, bones: { arm: b1 }, pose({ t = 0 }) { b0.rotation.z = .25; b1.rotation.z = Math.sin(t * 3) * .6 + 1.3; }, points: () => ({ head: [0, 1.42, 0] }) };
  },
  test_ball(G) { const g = new THREE.Group(), b = G.mesh(new THREE.SphereGeometry(.3, 48, 32), G.fig('#6c6c6c', { third: { at: .93, color: '#d3d3d3' } }), [0, .3, 0]); g.add(b); return { group: g, pose({ t = 0 }) { b.position.y = .3 + Math.abs(Math.sin(t * 4)) * .5; } }; },
  test_box(G) { const g = new THREE.Group(); g.add(G.box(.45, .45, .45, 0, G.fig('#a9a9a9', { mottle: .06 }))); g.add(G.box(.5, .08, .5, 0, G.fig('#7e7e7e'), [0, .45, 0])); return { group: g }; },
};
