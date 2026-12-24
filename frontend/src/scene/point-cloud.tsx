"use client";

import type { FilterKey, Filters } from "@/lib/api";
import { useApp } from "@/lib/store";
import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { startingDust } from "./dust";
import { POINTS, type Layout } from "./worlds";

const MORPH_SECONDS = 2.1;
/** Share of the morph that is spent waiting, so points leave one after another. */
const STAGGER = 0.4;

const vertexShader = /* glsl */ `
  attribute vec3 aFrom, aTo, cFrom, cTo;
  attribute float sFrom, sTo, aSeed, aGroup;
  uniform float uMix, uTime, uPixels, uFocus, uFocusOn, uPulse, uMotion, uSwirl;
  varying vec3 vColor;
  varying float vAlpha;

  float ease(float t) { return t < 0.5 ? 4.0 * t * t * t : 1.0 - pow(-2.0 * t + 2.0, 3.0) / 2.0; }

  void main() {
    float t = ease(clamp((uMix - aSeed * ${STAGGER.toFixed(2)}) / ${(1 - STAGGER).toFixed(2)}, 0.0, 1.0));
    vec3 p = mix(aFrom, aTo, t);

    float orbit = uSwirl * uTime / (1.0 + 0.55 * dot(p, p));
    p.xz = mat2(cos(orbit), -sin(orbit), sin(orbit), cos(orbit)) * p.xz;

    // In flight, points swirl around the centre and spread out instead of crossing in straight lines.
    float flight = sin(3.14159 * t) * uMotion;
    float turn = flight * (0.7 + 0.8 * aSeed);
    p.xz = mat2(cos(turn), -sin(turn), sin(turn), cos(turn)) * p.xz;
    p += flight * 1.5 * vec3(sin(aSeed * 91.0 + p.y), cos(aSeed * 57.0 + p.x), sin(aSeed * 73.0 + p.z));

    // At rest they breathe a little.
    p += uMotion * 0.018 * vec3(sin(uTime * 0.9 + aSeed * 60.0), cos(uTime * 0.7 + aSeed * 81.0), sin(uTime * 0.8 + aSeed * 37.0));

    // A ripple runs outwards when a filter changes.
    float ring = 1.0 - smoothstep(0.0, 1.3, abs(length(p.xz) - uPulse * 17.0));
    float ripple = ring * (1.0 - uPulse) * step(0.001, uPulse) * uMotion;
    p.y += ripple * 0.7;

    float lit = abs(aGroup - uFocus) < 0.5 ? 1.0 : 0.0;
    float dim = mix(1.0, mix(0.2, 1.35, lit), uFocusOn);

    vec4 view = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * view;
    gl_PointSize = clamp(mix(sFrom, sTo, t) * (1.0 + 0.4 * lit * uFocusOn + ripple) * uPixels / -view.z, 1.0, 26.0);
    vColor = mix(cFrom, cTo, t) * dim * (1.0 + ripple * 1.5);
    vAlpha = mix(0.34, 0.86, min(dim, 1.0)) * smoothstep(60.0, 16.0, -view.z);
  }
`;

const fragmentShader = /* glsl */ `
  varying vec3 vColor;
  varying float vAlpha;
  void main() {
    float d = length(gl_PointCoord - 0.5) * 2.0;
    float disc = 1.0 - smoothstep(0.25, 1.0, d);
    if (disc < 0.01) discard;
    gl_FragColor = vec4(vColor * (0.62 + 0.5 * disc * disc), disc * vAlpha);
  }
`;

function attribute(geometry: THREE.BufferGeometry, name: string) {
  return geometry.getAttribute(name) as THREE.BufferAttribute;
}

/** Start the next morph from where the points are now, even if the last one had not finished. */
function retarget(geometry: THREE.BufferGeometry, layout: Layout, mix: number) {
  const ease = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
  const seed = attribute(geometry, "aSeed").array;
  for (const [from, to, target, size] of [
    ["aFrom", "aTo", layout.positions, 3], ["cFrom", "cTo", layout.colors, 3], ["sFrom", "sTo", layout.sizes, 1],
  ] as const) {
    const a = attribute(geometry, from);
    const b = attribute(geometry, to);
    for (let i = 0; i < POINTS; i++) {
      const t = ease(Math.min(Math.max((mix - seed[i] * STAGGER) / (1 - STAGGER), 0), 1));
      for (let k = i * size; k < (i + 1) * size; k++) a.array[k] += (b.array[k] - a.array[k]) * t;
    }
    b.array.set(target);
    a.needsUpdate = b.needsUpdate = true;
  }
  const group = attribute(geometry, "aGroup");
  group.array.set(layout.groups);
  group.needsUpdate = true;
}

export function selectedGroup(layout: Layout | null, filters: Filters): number | null {
  const anchors = layout?.anchors ?? [];
  if (anchors.length < 2) return null;
  const selected = anchors.find((a) => Object.entries(a.filter ?? {}).some(([key, value]) => filters[key as FilterKey] === value));
  return selected ? selected.group : null;
}

export function PointCloud({ motion }: { motion: boolean }) {
  const layout = useApp((s) => s.layout);
  const hovered = useApp((s) => s.focus);
  const filters = useApp((s) => s.filters);
  // The place picked as a filter stays lit until something else is hovered.
  const focus = hovered ?? selectedGroup(layout, filters);
  const group = useRef<THREE.Group>(null);
  const points = useRef<THREE.Points>(null);
  const mix = useRef(1);
  const pulse = useRef(1);
  const invalidate = useThree((s) => s.invalidate);
  const height = useThree((s) => s.size.height);
  const dpr = useThree((s) => s.viewport.dpr);

  const geometry = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const { positions, colors, seeds } = startingDust();
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(POINTS * 3), 3));
    for (const name of ["aFrom", "aTo"]) g.setAttribute(name, new THREE.BufferAttribute(positions.slice(), 3));
    for (const name of ["cFrom", "cTo"]) g.setAttribute(name, new THREE.BufferAttribute(colors.slice(), 3));
    for (const name of ["sFrom", "sTo"]) g.setAttribute(name, new THREE.BufferAttribute(new Float32Array(POINTS).fill(0.5), 1));
    g.setAttribute("aGroup", new THREE.BufferAttribute(new Float32Array(POINTS).fill(-1), 1));
    g.setAttribute("aSeed", new THREE.BufferAttribute(seeds, 1));
    return g;
  }, []);

  const material = useMemo(
    () => new THREE.ShaderMaterial({
      vertexShader, fragmentShader, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: {
        uMix: { value: 1 }, uTime: { value: 0 }, uPixels: { value: 100 }, uFocus: { value: -1 },
        uFocusOn: { value: 0 }, uPulse: { value: 1 }, uMotion: { value: 1 }, uSwirl: { value: 0 },
      },
    }),
    [],
  );
  useEffect(() => () => { geometry.dispose(); material.dispose(); }, [geometry, material]);

  useEffect(() => {
    if (!layout) return;
    retarget(geometry, layout, mix.current);
    mix.current = motion ? 0 : 1;
    invalidate();
  }, [layout, geometry, motion, invalidate]);

  useEffect(() => { pulse.current = 0; invalidate(); }, [filters, invalidate]);
  useEffect(() => { invalidate(); }, [focus, invalidate]);

  useFrame((state, delta) => {
    const mesh = points.current;
    if (!mesh || !group.current) return;
    const dt = Math.min(delta, 0.05);
    const u = (mesh.material as THREE.ShaderMaterial).uniforms;
    mix.current = Math.min(mix.current + dt / MORPH_SECONDS, 1);
    pulse.current = Math.min(pulse.current + dt / 1.4, 1);
    u.uMix.value = mix.current;
    u.uPulse.value = pulse.current >= 1 ? 0 : pulse.current;
    u.uTime.value = state.clock.elapsedTime;
    u.uMotion.value = motion ? 1 : 0;
    u.uSwirl.value = motion && layout ? THREE.MathUtils.damp(u.uSwirl.value, layout.swirl, 1.5, dt) : 0;
    u.uPixels.value = height * dpr * 0.052;
    if (focus !== null) u.uFocus.value = focus;
    u.uFocusOn.value = motion ? THREE.MathUtils.damp(u.uFocusOn.value, focus === null ? 0 : 1, 9, dt) : focus === null ? 0 : 1;
    if (motion && layout) {
      // Worlds that do not spin settle back to facing the camera.
      const turn = group.current.rotation;
      if (layout.spin) turn.y += layout.spin * dt;
      else turn.y = THREE.MathUtils.damp(Math.atan2(Math.sin(turn.y), Math.cos(turn.y)), 0, 3.2, dt);
    }
  });

  return (
    <group ref={group} name="world">
      <points ref={points} geometry={geometry} material={material} frustumCulled={false} />
    </group>
  );
}
