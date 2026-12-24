/** Small synthesised sounds; nothing plays until the visitor turns sound on. */
import { useApp } from "./store";

type Cue = "travel" | "select" | "tick";

let context: AudioContext | null = null;
let ambient: GainNode | null = null;

function audio(): AudioContext {
  context ??= new AudioContext();
  if (context.state === "suspended") void context.resume();
  return context;
}

function envelope(ctx: AudioContext, peak: number, attack: number, release: number): GainNode {
  const gain = ctx.createGain();
  const now = ctx.currentTime;
  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.exponentialRampToValueAtTime(peak, now + attack);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + attack + release);
  gain.connect(ctx.destination);
  return gain;
}

function tone(ctx: AudioContext, from: number, to: number, seconds: number, peak: number) {
  const oscillator = ctx.createOscillator();
  oscillator.type = "sine";
  oscillator.frequency.setValueAtTime(from, ctx.currentTime);
  oscillator.frequency.exponentialRampToValueAtTime(to, ctx.currentTime + seconds);
  oscillator.connect(envelope(ctx, peak, 0.01, seconds));
  oscillator.start();
  oscillator.stop(ctx.currentTime + seconds + 0.1);
}

export function play(cue: Cue) {
  if (!useApp.getState().sound) return;
  const ctx = audio();
  if (cue === "tick") return tone(ctx, 1900, 1500, 0.05, 0.012);
  if (cue === "select") {
    tone(ctx, 520, 660, 0.25, 0.05);
    return tone(ctx, 780, 990, 0.35, 0.03);
  }
  // Travel: a breath of filtered noise that rises and falls.
  const seconds = 1.9;
  const buffer = ctx.createBuffer(1, ctx.sampleRate * seconds, ctx.sampleRate);
  const samples = buffer.getChannelData(0);
  for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
  const noise = ctx.createBufferSource();
  noise.buffer = buffer;
  const filter = ctx.createBiquadFilter();
  filter.type = "bandpass";
  filter.Q.value = 1.4;
  filter.frequency.setValueAtTime(180, ctx.currentTime);
  filter.frequency.exponentialRampToValueAtTime(1500, ctx.currentTime + 0.8);
  filter.frequency.exponentialRampToValueAtTime(240, ctx.currentTime + seconds);
  noise.connect(filter).connect(envelope(ctx, 0.11, 0.7, 1.1));
  noise.start();
}

/** A quiet chord under everything while sound is on. */
export function setAmbient(on: boolean) {
  if (!on && !ambient) return;
  const ctx = audio();
  if (!ambient) {
    ambient = ctx.createGain();
    ambient.gain.value = 0;
    const filter = ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.value = 520;
    filter.connect(ambient).connect(ctx.destination);
    for (const [frequency, detune] of [[110, -4], [164.81, 3], [220, 5], [277.18, -3]]) {
      const oscillator = ctx.createOscillator();
      oscillator.type = "triangle";
      oscillator.frequency.value = frequency;
      oscillator.detune.value = detune;
      oscillator.connect(filter);
      oscillator.start();
    }
  }
  ambient.gain.setTargetAtTime(on ? 0.028 : 0, ctx.currentTime, 0.8);
}
