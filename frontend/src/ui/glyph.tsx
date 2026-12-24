const PATHS = {
  core: <><circle cx="12" cy="12" r="3" /><circle cx="12" cy="12" r="8.5" strokeDasharray="3 3.4" /></>,
  time: <path d="M4 20v-5M8 20v-9M12 20V8M16 20V4M20 20v-7" />,
  map: <path d="M9 3.5 5 6 3.5 10.5 7 13l1.5 4 3 4 3.5-3.5 4-1.5 1.5-5-5-3L13 5z" />,
  products: <><circle cx="12" cy="12" r="3.4" /><circle cx="4.5" cy="8" r="1.6" /><circle cx="19" cy="6" r="1.9" /><circle cx="18.5" cy="17.5" r="1.4" /><circle cx="6.5" cy="18" r="2" /></>,
  people: <><circle cx="8" cy="9" r="3" /><circle cx="16.5" cy="7.5" r="2.2" /><path d="M2.5 19c.6-3.4 2.6-5.2 5.5-5.2s4.9 1.8 5.5 5.2M14.5 12.8c3.6-.7 6.2.8 7 4.2" /></>,
  future: <path d="M3 16c3-6 5-6 7-3s4 3 6-3M16 10l5-6M16 10l5 6" />,
  briefing: <path d="M4 5h16v11H9l-5 4zM8 9h8M8 12.5h5" />,
  reports: <path d="M4 5h16v14H4zM4 10h16M4 14.5h16M10 5v14" />,
  engine: <><circle cx="12" cy="12" r="3.2" /><path d="M12 2.5v4M12 17.5v4M2.5 12h4M17.5 12h4M5.3 5.3l2.8 2.8M15.9 15.9l2.8 2.8M18.7 5.3l-2.8 2.8M8.1 15.9l-2.8 2.8" /></>,
  search: <><circle cx="11" cy="11" r="6" /><path d="m16 16 4.5 4.5" /></>,
  sound: <path d="M4 9.5v5h3.5L12 19V5L7.5 9.5zM15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a8 8 0 0 1 0 11" />,
  mute: <path d="M4 9.5v5h3.5L12 19V5L7.5 9.5zM16 9.5l5 5M21 9.5l-5 5" />,
  close: <path d="m6 6 12 12M18 6 6 18" />,
  play: <path d="M7 4.5v15l12-7.5z" />,
  pause: <path d="M8 5v14M16 5v14" />,
  next: <path d="m9 5 7 7-7 7" />,
  back: <path d="m15 5-7 7 7 7" />,
  download: <path d="M12 4v11M7.5 11l4.5 4.5L16.5 11M5 20h14" />,
} as const;

export type GlyphName = keyof typeof PATHS;

export function Glyph({ name }: { name: GlyphName }) {
  return (
    <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      {PATHS[name]}
    </svg>
  );
}
