// Fixed-point development environment, no camera, network or personal data.
const scenarios = [[-12,0],[8,2],[15,-3],[-5,4],[-16,3],[11,-4],[4,5],[-9,-2]];
const clip = (x,n) => Math.max(-n,Math.min(n,x));
export function tune(id) {
  if (!Number.isInteger(id) || id < 0 || id >= 64) throw new Error('Invalid policy');
  const p = id >> 3, d = id & 7;
  return scenarios.map(([x,v]) => {
    let score = 0;
    for (let t=0;t<40;t++) {
      const u = clip(Math.trunc((-p*x-d*v)/4),6);
      v = clip(v+u,16); x += v;
      score += 4*Math.abs(x)+Math.abs(v)+Math.abs(u);
    }
    return score;
  });
}
