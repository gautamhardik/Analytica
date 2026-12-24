"use client";

import { useApp } from "@/lib/store";
import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef, type RefObject } from "react";
import * as THREE from "three";
import { coveredBy } from "./camera-rig";
import type { Anchor } from "./worlds";

/** The label buttons themselves are plain HTML, so they work with keyboard and screen readers. */
export function Labels({ container, onSelect, motion }: { container: RefObject<HTMLDivElement | null>; onSelect: (anchor: Anchor) => void; motion: boolean }) {
  const layout = useApp((s) => s.layout);
  const filters = useApp((s) => s.filters);
  const setFocus = useApp((s) => s.setFocus);
  const anchors = useMemo(() => layout?.anchors ?? [], [layout]);

  useEffect(() => {
    const root = container.current;
    if (!root) return;
    root.replaceChildren(...anchors.map((anchor) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "label";
      const name = document.createElement("span");
      name.textContent = anchor.label;
      button.append(name);
      if (anchor.value) {
        const value = document.createElement("b");
        value.textContent = anchor.value;
        button.append(value);
      }
      button.dataset.group = String(anchor.group);
      const [key, wanted] = Object.entries(anchor.filter ?? {})[0] ?? [];
      if (key) button.setAttribute("aria-pressed", String(filters[key as keyof typeof filters] === wanted));
      button.addEventListener("click", () => onSelect(anchor));
      button.addEventListener("pointerenter", () => setFocus(anchor.group));
      button.addEventListener("pointerleave", () => setFocus(null));
      button.addEventListener("focus", () => setFocus(anchor.group));
      button.addEventListener("blur", () => setFocus(null));
      return button;
    }));
    return () => root.replaceChildren();
  }, [anchors, container, filters, onSelect, setFocus]);

  return <LabelPlacer container={container} anchors={anchors} motion={motion} />;
}

const GAP = 6;

function LabelPlacer({ container, anchors, motion }: { container: RefObject<HTMLDivElement | null>; anchors: Anchor[]; motion: boolean }) {
  const size = useThree((s) => s.size);
  const panel = useApp((s) => s.panel);
  const invalidate = useThree((s) => s.invalidate);
  const born = useRef(0);
  const point = useMemo(() => new THREE.Vector3(), []);
  useEffect(() => { born.current = performance.now(); invalidate(); }, [anchors, invalidate]);

  // The words over the scene count as taken space.
  const words = useRef<[number, number, number, number][]>([]);
  useEffect(() => {
    const measure = () => {
      const before = String(words.current);
      words.current = [...document.querySelectorAll(".headline h1, .headline p, .headline .legend, .tour-text")].map((e) => {
        const r = e.getBoundingClientRect();
        return [r.left, r.top, r.right, r.bottom];
      });
      // With reduced motion nothing else asks for a frame once the words have moved.
      if (String(words.current) !== before) invalidate();
    };
    const timer = setInterval(measure, 500);
    return () => clearInterval(timer);
  }, [invalidate]);

  useFrame(({ camera, scene }) => {
    const root = container.current;
    if (!root) return;
    const world = scene.getObjectByName("world");
    const arrived = !motion || performance.now() - born.current > 1300;
    const placed = [...words.current];
    // Labels never sit under the reading panel.
    const covered = coveredBy(size.width, size.height, panel);
    const limit = size.width - covered.x;
    const floor = size.height - 90 - (covered.x ? 0 : covered.y);
    anchors.forEach((anchor, i) => {
      const element = root.children[i] as HTMLElement | undefined;
      if (!element) return;
      point.set(...anchor.position);
      if (world) point.applyMatrix4(world.matrixWorld);
      point.project(camera);
      const x = ((point.x + 1) / 2) * size.width;
      const y = ((1 - point.y) / 2) * size.height;
      const w = element.offsetWidth;
      const h = element.offsetHeight;
      const box: [number, number, number, number] = [x - w / 2 - GAP, y - h - GAP, x + w / 2 + GAP, y + GAP];
      const inside = point.z < 1 && box[0] > 0 && box[2] < limit && box[1] > 64 && box[3] < floor;
      const free = placed.every((p) => box[2] < p[0] || box[0] > p[2] || box[3] < p[1] || box[1] > p[3]);
      const pinned = element.getAttribute("aria-pressed") === "true" || element === document.activeElement;
      const visible = arrived && inside && (free || pinned);
      if (visible) placed.push(box);
      element.style.transform = `translate(${(x - w / 2).toFixed(1)}px, ${(y - h).toFixed(1)}px)`;
      element.classList.toggle("visible", visible);
    });
  });
  return null;
}
