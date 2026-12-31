// Where Blockbench puts the corners of every cube at some moment of an animation, worked out the way Blockbench does it, with the
// library it draws with (three.js 0.129). The answers are the reference for tests/test_models.py.
//   npm install three@0.129        then:  node tools/pose_reference.mjs MODEL.bbmodel animation:seconds ... > poses.json
// Blockbench's code followed here: js/outliner/outliner.js (the scene), js/animations/timeline_animators.js (interpolate,
// displayRotation/Position/Scale), js/animations/keyframe.js (catmullrom, bezier), js/formats/bbmodel.js (files before 5.0).
import fs from 'fs';
import {createRequire} from 'module';
const THREE = createRequire(process.cwd() + '/')('three');

const [file, ...moments] = process.argv.slice(2);
const model = JSON.parse(fs.readFileSync(file, 'utf8'));
const old = parseFloat(model.meta.format_version) < 5;
const rad = THREE.MathUtils.degToRad;
const groups = Object.fromEntries((model.groups || []).map(g => [g.uuid, g]));
const elements = Object.fromEntries(model.elements.map(e => [e.uuid, e]));

function scene(nodes, parent, origin, bones, cubes, bone) {
    for (const node of nodes) {
        const mesh = new THREE.Object3D();
        const it = typeof node === 'string' ? elements[node] : {...groups[node.uuid], ...node};
        const at = it.origin || [0, 0, 0];
        mesh.rotation.order = 'ZYX';
        mesh.rotation.set(...(it.rotation || [0, 0, 0]).map(rad));
        mesh.position.set(...at.map((v, i) => v - origin[i]));
        parent.add(mesh);
        if (typeof node === 'string') {
            const corners = [];
            for (let i = 0; i < 8; i++) corners.push([0, 1, 2].map(a => (i >> a & 1 ? it.to : it.from)[a] - at[a]));
            cubes.push({bone, mesh, corners});
        } else {
            bones[node.uuid] = {mesh, rest: mesh.rotation.clone(), at: mesh.position.clone()};
            scene(node.children || [], mesh, at, bones, cubes, it.name);
        }
    }
}

function value(k, point, axis, channel) {
    const dp = k.data_points[Math.min(point, k.data_points.length - 1)];
    const text = String(dp[axis] ?? (channel === 'scale' ? 1 : 0));
    const t = current;
    const Math_ = {sin: x => Math.sin(rad(x)), cos: x => Math.cos(rad(x))};
    const v = Function('math', 'query', `return ${text || 0}`)(Math_, {anim_time: t});
    const flip = old && (axis === 'x' && channel !== 'scale' || axis === 'y' && channel === 'rotation');
    return flip ? -v : v;
}

let current = 0;
function interpolate(keys, channel, loop) {
    const sorted = keys.slice().sort((a, b) => a.time - b.time);
    const time = current, eps = 1 / 1200;
    let before, after;
    for (const k of sorted) {
        if (k.time < time) before = k;
        else if (!after) after = k;
    }
    const axes = ['x', 'y', 'z'];
    const exact = k => k && Math.abs(k.time - time) < eps;
    let one = exact(before) ? before : exact(after) ? after : before && before.interpolation === 'step' ? before : !after ? before : !before ? after : null;
    if (one) {
        const point = one.time > time || exact(one) ? 0 : one.data_points.length - 1;
        return axes.map(a => value(one, point, a, channel));
    }
    const alpha = (time - before.time) / (after.time - before.time);
    const i = sorted.indexOf(before);
    const lin = k => k.interpolation === 'linear';
    if (lin(before) && (lin(after) || after.interpolation === 'step'))
        return axes.map(a => { const x = value(before, 1, a, channel); return x + (value(after, 0, a, channel) - x) * alpha; });
    if (before.interpolation === 'catmullrom' || after.interpolation === 'catmullrom') {
        let pre = sorted[i - 1], post = sorted[i + 2];
        if (loop === 'loop' && sorted.length >= 3) { pre = pre || sorted.at(-2); post = post || sorted[1]; }
        return axes.map(a => {
            const v = [];
            if (pre) v.push(new THREE.Vector2(pre.time, value(pre, 1, a, channel)));
            v.push(new THREE.Vector2(before.time, value(before, 1, a, channel)), new THREE.Vector2(after.time, value(after, 0, a, channel)));
            if (post) v.push(new THREE.Vector2(post.time, value(post, 0, a, channel)));
            return new THREE.SplineCurve(v).getPoint((alpha + (pre ? 1 : 0)) / (v.length - 1)).y;
        });
    }
    return axes.map((a, n) => {
        const flip = old && (a === 'x' && channel !== 'scale' || a === 'y' && channel === 'rotation') ? -1 : 1;
        const handle = (k, name) => k.interpolation === 'bezier' && k[name] ? k[name][n] : 0;
        const gap = after.time - before.time;
        const x = value(before, 1, a, channel), y = value(after, 0, a, channel);
        const curve = new THREE.CubicBezierCurve(new THREE.Vector2(before.time, x),
            new THREE.Vector2(before.time + THREE.MathUtils.clamp(handle(before, 'bezier_right_time'), 0, gap), x + flip * handle(before, 'bezier_right_value')),
            new THREE.Vector2(after.time + THREE.MathUtils.clamp(handle(after, 'bezier_left_time'), -gap, 0), y + flip * handle(after, 'bezier_left_value')),
            new THREE.Vector2(after.time, y));
        const points = curve.getPoints(2000);
        return points.reduce((p, q) => Math.abs(q.x - time) < Math.abs(p.x - time) ? q : p).y;
    });
}

const out = {};
for (const moment of moments) {
    const [name, seconds] = moment.split(':');
    current = Number(seconds);
    const root = new THREE.Object3D(), bones = {}, cubes = [];
    scene(model.outliner, root, [0, 0, 0], bones, cubes, '');
    const animation = model.animations.find(a => a.name === name);
    for (const [uuid, animator] of Object.entries(animation.animators)) {
        const bone = bones[uuid];
        if (!bone) continue;
        for (const channel of ['rotation', 'position', 'scale']) {
            const keys = animator.keyframes.filter(k => k.channel === channel);
            if (!keys.length) continue;
            const v = interpolate(keys, channel, animation.loop);
            if (channel === 'rotation') { bone.mesh.rotation.x += rad(v[0]); bone.mesh.rotation.y += rad(v[1]); bone.mesh.rotation.z += rad(v[2]); }
            else if (channel === 'position') bone.mesh.position.add(new THREE.Vector3(...v));
            else bone.mesh.scale.set(...v);
        }
    }
    root.updateMatrixWorld(true);
    const poses = out[moment] = {};
    for (const c of cubes)
        for (const p of c.corners)
            (poses[c.bone] ||= []).push(new THREE.Vector3(...p).applyMatrix4(c.mesh.matrixWorld).toArray().map(v => Math.round(v / 16 * 1e5) / 1e5));
}
console.log(JSON.stringify(out));
