// The Studio's icons: simple line drawings on a 24 px grid, drawn for the Studio (d: one path; c: circles cx, cy, r).
export interface IconShape {
  d?: string;
  c?: [number, number, number][];
}

export const ICONS: Record<string, IconShape> = {
  home: { d: "M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z" },
  sliders: { d: "M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1", c: [[15, 6, 2], [9, 12, 2], [17, 18, 2]] },
  zap: { d: "M13 2L4 14h7l-1 8 9-12h-7z" },
  star: { d: "M12 3l2.8 5.7 6.2.9-4.5 4.4 1 6.2-5.5-2.9-5.5 2.9 1-6.2L3 9.6l6.2-.9z" },
  sword: { d: "M14 4h6v6L9 21l-3-3L17 7M4 15l5 5M3 21l3-3" },
  hash: { d: "M5 9h14M5 15h14M10 3L8 21M16 3l-2 18" },
  type: { d: "M4 7V4h16v3M9 20h6M12 4v16" },
  image: { d: "M4 5h16v14H4zM20 16l-5-5-9 8", c: [[9, 10, 1.5]] },
  braces: { d: "M8 3H7a2 2 0 0 0-2 2v4a2 2 0 0 1-2 2 2 2 0 0 1 2 2v5a2 2 0 0 0 2 2h1M16 3h1a2 2 0 0 1 2 2v4a2 2 0 0 0 2 2 2 2 0 0 0-2 2v5a2 2 0 0 1-2 2h-1" },
  globe: { d: "M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18", c: [[12, 12, 9]] },
  repeat: { d: "M17 2l4 4-4 4M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4M21 13v2a3 3 0 0 1-3 3H3" },
  bone: { d: "M8.5 8.5l7 7", c: [[5, 7, 2], [7, 5, 2], [17, 19, 2], [19, 17, 2]] },
  fit: { d: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" },
  // the Rigs page's rows (1.3.1)
  move: { d: "M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3" },
  boneadd: { d: "M6.5 13.5l4 4M17 3v8M13 7h8", c: [[3.8, 13, 1.8], [5.5, 11.2, 1.8], [11.2, 20, 1.8], [13, 18.3, 1.8]] },
  circle: { d: "M12 12h.01", c: [[12, 12, 8]] },
  mask: { d: "M5 6l10-2 5 8-6 8-9-3z" },
  brush: { d: "M20 4l-8 8M15 7l2 2M11.5 12.5c-2-1.5-5-.5-5.5 2.5-.3 2-1.2 3-3 3.5 3.5 1.5 7.5.5 8.8-2 .7-1.3.6-3-.3-4z" },
  tint: { d: "M12 3c4 5 6 8 6 11a6 6 0 0 1-12 0c0-3 2-6 6-11zM12 20V9" },
  wave: { d: "M3 12c2.2-5 4.6-5 6.8 0s4.6 5 6.8 0c1-2.3 2.2-3.5 4.4-3.5" },
  eye: { d: "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z", c: [[12, 12, 3]] },
  import: { d: "M12 3v11M7 9.5l5 4.5 5-4.5M4 16v4h16v-4" },
  spine: { d: "M12 3v18M8 6h8M7 10h10M8 14h8M9.5 18h5" },
  export: { d: "M12 14V3M7 7.5L12 3l5 4.5M4 16v4h16v-4" },
  pause: { d: "M8 5v14M16 5v14" },
  mesh: { d: "M3 3h18v18H3zM3 3l18 18M12 3v18M3 12h18M12 3l9 9M3 12l9 9" },
  "file-plus": { d: "M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8zM14 3v5h5M12 12v6M9 15h6" },
  "folder-open": { d: "M3 18V7a1 1 0 0 1 1-1h5l2 2h7a1 1 0 0 1 1 1v2M3 18l3-7h16l-3 7z" },
  folder: { d: "M3 6a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z" },
  undo: { d: "M9 14L4 9l5-5M4 9h11a5 5 0 0 1 0 10h-3" },
  redo: { d: "M15 14l5-5-5-5M20 9H9a5 5 0 0 0 0 10h3" },
  save: { d: "M5 3h11l3 3v14a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM8 3v5h7V3M8 21v-7h8v7" },
  "check-circle": { d: "M8 12l3 3 5-6", c: [[12, 12, 9]] },
  play: { d: "M7 4l13 8-13 8z" },
  package: { d: "M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10" },
  search: { d: "M20 20l-4.5-4.5", c: [[11, 11, 6]] },
  "chevron-down": { d: "M6 9l6 6 6-6" },
  "chevron-right": { d: "M9 6l6 6-6 6" },
  x: { d: "M6 6l12 12M18 6L6 18" },
  info: { d: "M12 11v5M12 8h.01", c: [[12, 12, 9]] },
  alert: { d: "M12 3l10 18H2zM12 10v4M12 17h.01" },
  check: { d: "M5 12l5 5 9-10" },
  gamepad: { d: "M6 8h12a4 4 0 0 1 4 4v1a4 4 0 0 1-7 2.6L13.5 14h-3L9 15.6A4 4 0 0 1 2 13v-1a4 4 0 0 1 4-4zM7 10v4M5 12h4M16 11h.01M18 13h.01" },
  plus: { d: "M12 5v14M5 12h14" },
  clock: { d: "M12 7v5l3 2", c: [[12, 12, 9]] },
};

// the toolbar's and the panels' icons (the sections' come from sections.ts)
export const TOOLBAR_ICONS = ["file-plus", "folder-open", "undo", "redo", "save", "check-circle", "play", "package", "search",
  "chevron-down", "chevron-right", "x", "info", "alert", "check", "gamepad", "plus", "clock", "folder"];
