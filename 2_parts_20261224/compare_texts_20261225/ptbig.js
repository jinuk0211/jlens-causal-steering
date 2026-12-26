// Lazy reader for torch.save files larger than memory: open(file) -> object; tensors are {shape, type, read(start, count) -> Float32Array}
const fs = require('fs');
const half = h => { const s = h & 0x8000 ? -1 : 1, e = (h >> 10) & 31, f = h & 1023; return e === 0 ? s * f * 2 ** -24 : e === 31 ? (f ? NaN : s * Infinity) : s * (1 + f / 1024) * 2 ** (e - 15); };
const HALF = new Float32Array(65536); for (let i = 0; i < 65536; i++) HALF[i] = half(i);
exports.open = file => {
  const fd = fs.openSync(file, 'r'), size = fs.fstatSync(fd).size, at = (o, n) => { const b = Buffer.alloc(n); let g = 0; while (g < n) { const r = fs.readSync(fd, b, g, Math.min(n - g, 1 << 30), o + g); if (!r) throw new Error('short read'); g += r; } return b; };
  const tail = at(Math.max(0, size - 70000), Math.min(size, 70000)); let e = tail.length - 22; while (e >= 0 && tail.readUInt32LE(e) !== 0x06054b50) e--;
  let n = tail.readUInt16LE(e + 10), cs = tail.readUInt32LE(e + 12), off = tail.readUInt32LE(e + 16);
  if (n === 0xffff || off === 0xffffffff || cs === 0xffffffff) { const z = at(Number(tail.readBigUInt64LE(e - 20 + 8)), 56); n = Number(z.readBigUInt64LE(32)); cs = Number(z.readBigUInt64LE(40)); off = Number(z.readBigUInt64LE(48)); }
  const c = at(off, cs), Z = {}; let p = 0;
  for (let i = 0; i < n; i++) {
    const nl = c.readUInt16LE(p + 28), xl = c.readUInt16LE(p + 30), cl = c.readUInt16LE(p + 32), name = c.toString('utf8', p + 46, p + 46 + nl);
    let cz = c.readUInt32LE(p + 20), us = c.readUInt32LE(p + 24), lh = c.readUInt32LE(p + 42);
    for (let x = p + 46 + nl; x < p + 46 + nl + xl;) { const id = c.readUInt16LE(x), l = c.readUInt16LE(x + 2); if (id === 1) { let y = x + 4; if (us === 0xffffffff) { us = Number(c.readBigUInt64LE(y)); y += 8; } if (cz === 0xffffffff) { cz = Number(c.readBigUInt64LE(y)); y += 8; } if (lh === 0xffffffff) lh = Number(c.readBigUInt64LE(y)); } x += 4 + l; }
    const h = at(lh, 30); Z[name.slice(name.indexOf('/') + 1)] = { start: lh + 30 + h.readUInt16LE(26) + h.readUInt16LE(28), size: us };
    p += 46 + nl + xl + cl;
  }
  const q = at(Z['data.pkl'].start, Z['data.pkl'].size), S = [], M = [], memo = {}; let i = 0; const pop = () => S.splice(M.pop());
  const tensor = (st, o, shape) => ({ shape, type: st.type, read(a, k) { const w = st.type === 'HalfStorage' ? 2 : 4, b = at(st.z.start + w * (o + a), w * k), d = new Float32Array(k); if (w === 2) { const u = new Uint16Array(b.buffer, b.byteOffset, k); for (let j = 0; j < k; j++) d[j] = HALF[u[j]]; } else for (let j = 0; j < k; j++) d[j] = b.readFloatLE(4 * j); return d; } });
  for (;;) {
    const op = q[i++];
    if (op === 0x80) i++; else if (op === 0x2e) return S[S.length - 1]; else if (op === 0x28) M.push(S.length);
    else if (op === 0x5d || op === 0x29) S.push([]); else if (op === 0x7d) S.push({});
    else if (op === 0x71) memo[q[i++]] = S[S.length - 1]; else if (op === 0x72) { memo[q.readUInt32LE(i)] = S[S.length - 1]; i += 4; }
    else if (op === 0x68) S.push(memo[q[i++]]); else if (op === 0x6a) { S.push(memo[q.readUInt32LE(i)]); i += 4; }
    else if (op === 0x58) { const k = q.readUInt32LE(i); S.push(q.toString('utf8', i + 4, i + 4 + k)); i += 4 + k; }
    else if (op === 0x4b) S.push(q[i++]); else if (op === 0x4d) { S.push(q.readUInt16LE(i)); i += 2; } else if (op === 0x4a) { S.push(q.readInt32LE(i)); i += 4; }
    else if (op === 0x47) { S.push(q.readDoubleBE(i)); i += 8; }
    else if (op === 0x8a) { const k = q[i++]; let v = 0; for (let j = 0; j < k; j++) v += q[i + j] * 256 ** j; S.push(v); i += k; }
    else if (op === 0x88) S.push(true); else if (op === 0x89) S.push(false); else if (op === 0x4e) S.push(null);
    else if (op === 0x63) { const a = q.indexOf(10, i), b = q.indexOf(10, a + 1); S.push({ g: q.toString('utf8', i, a) + '.' + q.toString('utf8', a + 1, b) }); i = b + 1; }
    else if (op === 0x74) S.push(pop()); else if (op === 0x85) S.push(S.splice(-1)); else if (op === 0x86) S.push(S.splice(-2)); else if (op === 0x87) S.push(S.splice(-3));
    else if (op === 0x51) { const t = S.pop(); S.push({ type: t[1].g.split('.').pop(), z: Z['data/' + t[2]] }); }
    else if (op === 0x52) { const a = S.pop(), f = S.pop(); S.push(f.g.endsWith('_rebuild_tensor_v2') ? tensor(a[0], a[1], a[2]) : f.g.endsWith('OrderedDict') ? {} : { call: f.g, a }); }
    else if (op === 0x61) { const v = S.pop(); S[S.length - 1].push(v); } else if (op === 0x65) { const v = pop(); for (const x of v) S[S.length - 1].push(x); }
    else if (op === 0x73) { const v = S.pop(), k = S.pop(); S[S.length - 1][k] = v; } else if (op === 0x75) { const v = pop(), o = S[S.length - 1]; for (let k = 0; k < v.length; k += 2) o[v[k]] = v[k + 1]; }
    else throw new Error('opcode ' + op.toString(16) + ' at ' + i);
  }
};
