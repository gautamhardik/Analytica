"use client";

import { useApp } from "@/lib/store";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Bloom, EffectComposer, Vignette } from "@react-three/postprocessing";
import { Component, useCallback, useRef, useState, type ReactNode } from "react";
import * as THREE from "three";
import { useReducedMotion } from "@/lib/hooks";
import { play } from "@/lib/sound";
import { CameraRig } from "./camera-rig";
import { Labels } from "./labels";
import { PointCloud } from "./point-cloud";
import type { Anchor } from "./worlds";

/** Lowers resolution, then drops the glow, when frames take too long. */
function Governor({ onSlow }: { onSlow: () => void }) {
  const setDpr = useThree((s) => s.setDpr);
  const stats = useRef({ time: 0, frames: 0, steps: 0 });
  useFrame((_, delta) => {
    const s = stats.current;
    if (delta > 0.5) return; // the tab was in the background
    s.time += delta;
    s.frames += 1;
    if (s.time < 2) return;
    const fps = s.frames / s.time;
    s.time = s.frames = 0;
    if (fps >= 38 || s.steps > 1) return;
    s.steps += 1;
    if (s.steps === 1) setDpr(1);
    else onSlow();
  });
  return null;
}

class SceneBoundary extends Component<{ onError: () => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() { this.props.onError(); }
  render() { return this.state.failed ? null : this.props.children; }
}

export default function Scene() {
  const labels = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  const [glow, setGlow] = useState(true);
  const toggleFilter = useApp((s) => s.toggleFilter);
  const failScene = useApp((s) => s.failScene);

  const select = useCallback((anchor: Anchor) => {
    const [key, value] = Object.entries(anchor.filter ?? {})[0] ?? [];
    if (!key || !value) return;
    play("select");
    toggleFilter(key as Parameters<typeof toggleFilter>[0], value);
  }, [toggleFilter]);

  return (
    <SceneBoundary onError={failScene}>
      <div className="scene">
        <Canvas
          aria-hidden
          dpr={[1, 1.75]}
          frameloop={reduced ? "demand" : "always"}
          camera={{ fov: 42, near: 0.1, far: 120, position: [0, 2, 26] }}
          gl={{ antialias: false, powerPreference: "high-performance", alpha: true }}
          onCreated={({ gl }) => {
            gl.toneMapping = THREE.NoToneMapping;
            gl.domElement.addEventListener("webglcontextlost", failScene, { once: true });
          }}
        >
          <CameraRig motion={!reduced} />
          <PointCloud motion={!reduced} />
          <Labels container={labels} onSelect={select} motion={!reduced} />
          {!reduced && <Governor onSlow={() => setGlow(false)} />}
          {glow && (
            <EffectComposer multisampling={0}>
              <Bloom mipmapBlur intensity={0.6} luminanceThreshold={0.3} luminanceSmoothing={0.45} radius={0.66} />
              <Vignette eskil={false} offset={0.22} darkness={0.72} />
            </EffectComposer>
          )}
        </Canvas>
      </div>
      <div ref={labels} className="labels" role="group" aria-label="Places in this world" />
    </SceneBoundary>
  );
}
