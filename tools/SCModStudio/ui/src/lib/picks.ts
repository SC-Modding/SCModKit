// The Studio's own checks (tools\SCModKit\check_cuts\pieces_panel_check.mjs) answer the Pieces panel's file dialogs by
// queuing paths in window.__scmkPicks; only a debug build takes them (a released Studio always opens the dialog).

/** Built by `tauri build --debug` (or the dev server): the checks' hook is on. Set at build time (vite.config.ts). */
export const CHECKS_ON: boolean = typeof __SCMK_DEBUG__ !== "undefined" && __SCMK_DEBUG__;

/** The next path a check queued, taken off the queue, when `on`; else null (the dialog opens). */
export function queuedPick(win: { __scmkPicks?: string[] }, on: boolean): string | null {
  if (!on || !win.__scmkPicks?.length) return null;
  return win.__scmkPicks.shift()!;
}
