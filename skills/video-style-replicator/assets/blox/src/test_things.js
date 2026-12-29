// a plain block figure and a ball: to test the light
import * as THREE from 'three';
export const things = {
  test_figure(G) { const g = new THREE.Group(), sk = G.skin('#e9b48e'), c = G.fig('#c8372c', { rough: .8, sheen: .4 }), t = G.fig('#33415c', { rough: .85 }), k = G.fig('#15110f', { rough: .4 }), hair = G.fig('#e0701c', { rough: .38 });
    g.add(G.box(.5, .5, .25, .03, c, [0, .5, 0]), G.box(.24, .5, .245, .03, t, [-.125, 0, 0]), G.box(.24, .5, .245, .03, t, [.125, 0, 0])); const arm = s => { const a = new THREE.Group(); a.position.set(s * .375, .97, 0); a.add(G.box(.245, .28, .245, .03, c, [0, -.25, 0]), G.box(.235, .24, .235, .03, sk, [0, -.48, 0])); g.add(a); return a; }, L = arm(1), R = arm(-1);
    const h = new THREE.Group(); h.position.set(0, 1.0, 0); g.add(h); h.add(G.lathe([[0, 0], [.11, 0], [.142, .03], [.15, .07], [.15, .22], [.138, .265], [.1, .29], [0, .295]], sk)); for (const s of [-1, 1]) h.add(G.mesh(new THREE.SphereGeometry(.02, 16, 12), k, [s * .052, .16, .139], [0, 0, 0]));
    const rn = G.rnd(4); for (let i = 0; i < 46; i++) { const a = rn() * 6.28, y = rn(); const m = G.mesh(new THREE.ConeGeometry(.035 + rn() * .02, .13 + rn() * .08, 5), hair, [Math.cos(a) * .12 * (1 - y * .4), .2 + y * .12, Math.sin(a) * .12 * (1 - y * .4) - .02]); m.lookAt(Math.cos(a) * 2, 1.2 + y * 3, Math.sin(a) * 2 - .3); m.rotateX(1.57); if (Math.sin(a) > .55 && y < .5) continue; h.add(m); }
    return { group: g, pose(s) { const t = s.t || 0; h.rotation.y = Math.sin(t) * .3; L.rotation.x = -.3 + Math.sin(t * 2) * .2; R.rotation.x = .3 - Math.sin(t * 2) * .2; }, points: () => ({ head: [0, 1.15, 0] }) }; },
  test_ball(G) { const g = new THREE.Group(); g.add(G.mesh(new THREE.SphereGeometry(.25, 48, 32), G.mat('#f2c230', { rough: .18, clear: 1 }), [0, .25, 0])); return { group: g }; },
};
