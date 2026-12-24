import { POINTS, seeded } from "./worlds";

/** Where the points start before the first world has loaded: a wide, dim cloud. */
export function startingDust() {
  const random = seeded(42);
  const positions = new Float32Array(POINTS * 3);
  const colors = new Float32Array(POINTS * 3);
  const seeds = new Float32Array(POINTS);
  for (let i = 0; i < POINTS; i++) {
    const a = random() * Math.PI * 2;
    const r = 6 + random() * 24;
    positions.set([Math.cos(a) * r, (random() - 0.5) * 16, Math.sin(a) * r], i * 3);
    colors.set([0.2, 0.27, 0.25], i * 3);
    seeds[i] = random();
  }
  return { positions, colors, seeds };
}
