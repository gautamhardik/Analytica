"use client";

import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { search, type FilterKey, type FilterOptions } from "@/lib/api";
import { usePlatform } from "@/lib/hooks";
import { play } from "@/lib/sound";
import { useApp } from "@/lib/store";
import { filterLabel } from "./lens";
import { WORLDS } from "./shell";

const HOME: Record<FilterKey, string> = { month: "/time/", state: "/map/", category: "/products/", seller: "/products/", segment: "/people/" };

/** Jump to a world, or find a month, state, category or seller and look at it there. */
export function Palette() {
  const open = useApp((s) => s.paletteOpen);
  const setOpen = useApp((s) => s.setPaletteOpen);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (open) dialog.current?.showModal();
    else dialog.current?.close();
  }, [open]);
  return (
    <dialog ref={dialog} className="palette" aria-label="Search" onClose={() => setOpen(false)}
      onClick={(e) => { if (e.target === dialog.current) setOpen(false); }}>
      {open && <PaletteBody close={() => setOpen(false)} />}
    </dialog>
  );
}

function PaletteBody({ close }: { close: () => void }) {
  const router = useRouter();
  const filters = useApp((s) => s.filters);
  const toggleFilter = useApp((s) => s.toggleFilter);
  const { data: options } = usePlatform<FilterOptions>("filters");
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);
  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), 160);
    return () => clearTimeout(timer);
  }, [text]);
  const { data: found, error, isFetching } = useQuery({
    queryKey: ["search", query],
    queryFn: () => search(query, options!),
    enabled: query.length >= 2 && Boolean(options),
  });

  const worlds = WORLDS.filter((w) => w.name.toLowerCase().includes(text.trim().toLowerCase()))
    .map((w) => ({ id: w.href, label: w.name, kind: "World", go: () => router.push(w.href) }));
  const matches = (query.length >= 2 ? found ?? [] : []).map((r) => ({
    id: `${r.kind}-${r.value}`, label: r.kind === "month" ? filterLabel("month", r.value) : r.label, kind: r.kind,
    go: () => {
      if (filters[r.kind] !== r.value) toggleFilter(r.kind, r.value);
      router.push(HOME[r.kind]);
    },
  }));
  const items = [...matches, ...worlds];
  const selected = Math.min(index, Math.max(items.length - 1, 0));
  const choose = (item: (typeof items)[number] | undefined) => {
    if (!item) return;
    play("select");
    item.go();
    close();
  };

  return (
    <>
      <input
        autoFocus type="text" role="combobox" aria-expanded aria-controls="palette-list" aria-label="Search months, states, categories, sellers and worlds"
        aria-activedescendant={items[selected] ? `palette-${selected}` : undefined}
        placeholder="São Paulo, toys, 2017-11…" value={text} maxLength={64}
        onChange={(e) => { setText(e.target.value); setIndex(0); }}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setIndex((selected + 1) % Math.max(items.length, 1)); }
          if (e.key === "ArrowUp") { e.preventDefault(); setIndex((selected - 1 + items.length) % Math.max(items.length, 1)); }
          if (e.key === "Enter") { e.preventDefault(); choose(items[selected]); }
        }}
      />
      <ul id="palette-list" role="listbox" aria-label="Results">
        {items.map((item, i) => (
          <li key={item.id} id={`palette-${i}`} role="option" aria-selected={i === selected}
            onPointerEnter={() => setIndex(i)} onClick={() => choose(item)}>
            <span>{item.label}</span><small>{item.kind}</small>
          </li>
        ))}
      </ul>
      {error ? <p className="error">Search failed. {error.message}</p>
        : !items.length && !isFetching && query === text.trim() ? <p className="hint">Nothing matches “{text}”.</p> : null}
    </>
  );
}
