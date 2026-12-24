"use client";

import { useApp } from "@/lib/store";
import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useRef } from "react";
import * as THREE from "three";

const MAX_YAW = 1.3;
const clamp = THREE.MathUtils.clamp;

const WIDE = 1000;

/** Pixels of the window that the reading panel covers: a column on wide screens, a sheet on narrow ones. */
export function coveredBy(width: number, height: number, panel: boolean): { x: number; y: number } {
  // The headline sits at the bottom left, so the world moves up a little.
  if (width > WIDE) return { x: panel ? 440 : 0, y: panel ? height * 0.1 : 0 };
  return { x: 0, y: panel ? height * 0.24 : 0 };
}

const freeWidth = (width: number, panel: boolean) => width - (width > WIDE && panel ? 440 : 0);

/** Flies to each world's viewpoint; drag to look around, wheel or pinch to move closer. */
export function CameraRig({ motion }: { motion: boolean }) {
  const layout = useApp((s) => s.layout);
  const canvas = useThree((s) => s.gl.domElement);
  const width = useThree((s) => s.size.width);
  const height = useThree((s) => s.size.height);
  const panel = useApp((s) => s.panel);
  const invalidate = useThree((s) => s.invalidate);
  const user = useRef({ yaw: 0, pitch: 0, zoom: 1, px: 0, py: 0 });
  const eyeRef = useRef({ position: new THREE.Vector3(0, 2, 26), target: new THREE.Vector3(), goal: new THREE.Vector3(), offset: new THREE.Spherical(), shiftX: 0, shiftY: 0 });

  useEffect(() => { Object.assign(user.current, { yaw: 0, pitch: 0, zoom: 1 }); }, [layout?.key]);

  useEffect(() => {
    const pointers = new Map<number, PointerEvent>();
    const spread = () => {
      const [a, b] = [...pointers.values()];
      return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
    };
    const down = (e: PointerEvent) => { pointers.set(e.pointerId, e); canvas.setPointerCapture(e.pointerId); };
    const move = (e: PointerEvent) => {
      const u = user.current;
      const last = pointers.get(e.pointerId);
      if (last && pointers.size === 1) {
        u.yaw = clamp(u.yaw - (e.clientX - last.clientX) * 0.005, -MAX_YAW, MAX_YAW);
        u.pitch = clamp(u.pitch - (e.clientY - last.clientY) * 0.004, -0.9, 0.6);
      }
      const before = pointers.size === 2 ? spread() : 0;
      if (last) pointers.set(e.pointerId, e);
      if (before) u.zoom = clamp((u.zoom * before) / Math.max(spread(), 1), 0.35, 1.7);
      u.px = e.clientX / window.innerWidth - 0.5;
      u.py = e.clientY / window.innerHeight - 0.5;
      invalidate();
    };
    const up = (e: PointerEvent) => pointers.delete(e.pointerId);
    const wheel = (e: WheelEvent) => {
      e.preventDefault();
      user.current.zoom = clamp(user.current.zoom * Math.exp(e.deltaY * 0.0011), 0.35, 1.7);
      invalidate();
    };
    canvas.addEventListener("pointerdown", down);
    canvas.addEventListener("pointermove", move);
    canvas.addEventListener("pointerup", up);
    canvas.addEventListener("pointercancel", up);
    canvas.addEventListener("wheel", wheel, { passive: false });
    return () => {
      canvas.removeEventListener("pointerdown", down);
      canvas.removeEventListener("pointermove", move);
      canvas.removeEventListener("pointerup", up);
      canvas.removeEventListener("pointercancel", up);
      canvas.removeEventListener("wheel", wheel);
    };
  }, [canvas, invalidate]);

  useFrame(({ camera }, delta) => {
    const view = layout?.camera ?? { position: [0, 2, 20], target: [0, 0, 0] };
    const u = user.current;
    const eye = eyeRef.current;
    const dt = Math.min(delta, 0.05);
    const rate = motion ? 2.4 : 1000;
    eye.goal.set(...(view.target as [number, number, number]));
    eye.target.x = THREE.MathUtils.damp(eye.target.x, eye.goal.x, rate, dt);
    eye.target.y = THREE.MathUtils.damp(eye.target.y, eye.goal.y, rate, dt);
    eye.target.z = THREE.MathUtils.damp(eye.target.z, eye.goal.z, rate, dt);

    eye.goal.set(...(view.position as [number, number, number])).sub(new THREE.Vector3(...(view.target as [number, number, number])));
    eye.offset.setFromVector3(eye.goal);
    // Narrow screens need more distance to fit the same world.
    eye.offset.radius *= u.zoom * clamp(1180 / Math.max(freeWidth(width, panel), 1), 1, 2.4);
    eye.offset.theta += u.yaw + (motion ? u.px * 0.12 : 0);
    eye.offset.phi = clamp(eye.offset.phi + u.pitch + (motion ? u.py * 0.08 : 0), 0.12, 1.62);
    eye.goal.setFromSpherical(eye.offset).add(eye.target);
    eye.position.x = THREE.MathUtils.damp(eye.position.x, eye.goal.x, rate, dt);
    eye.position.y = THREE.MathUtils.damp(eye.position.y, eye.goal.y, rate, dt);
    eye.position.z = THREE.MathUtils.damp(eye.position.z, eye.goal.z, rate, dt);
    camera.position.copy(eye.position);
    camera.lookAt(eye.target);
    // Keep the world in the middle of the free space beside (or above) the reading panel.
    const covered = coveredBy(width, height, panel);
    eye.shiftX = THREE.MathUtils.damp(eye.shiftX, covered.x / 2, rate, dt);
    eye.shiftY = THREE.MathUtils.damp(eye.shiftY, covered.y / 2, rate, dt);
    (camera as THREE.PerspectiveCamera).setViewOffset(width, height, eye.shiftX, eye.shiftY, width, height);
  });
  return null;
}
