<script lang="ts">
  // The preview of a link or an edit: the game's picture, read from the game by reference (never copied), beside the
  // mod's own (a link), or with the edit laid on it with CSS (close to the game's result, not exact).
  import { editAsCss, type Edit } from "./preview";

  let { kind, game, mine, edit, hasGame, loadGame, loadMine, small = false }: {
    kind: "link" | "edit";
    game: string;
    mine: string;
    edit: Edit | null;
    hasGame: boolean;
    loadGame: (name: string) => Promise<string | null>;
    loadMine: (name: string) => Promise<string | null>;
    small?: boolean;     // in a form's dialog: shorter pictures
  } = $props();

  let gameUrl = $state<string | null>(null);
  let mineUrl = $state<string | null>(null);
  let size = $state<{ w: number; h: number } | undefined>(undefined);
  let loading = $state(false);
  // the pictures load again only when a name changes, not when an edit's numbers do
  const gameName = $derived(game);
  const mineName = $derived(kind === "link" ? mine : (edit?.layer ?? ""));

  $effect(() => {
    const g = gameName;
    const m = mineName;
    let live = true;
    loading = true;
    size = undefined;
    Promise.all([hasGame && g ? loadGame(g) : Promise.resolve(null), m ? loadMine(m) : Promise.resolve(null)]).then(([a, b]) => {
      if (!live) {
        for (const u of [a, b]) if (u) URL.revokeObjectURL(u);
        return;
      }
      gameUrl = a;
      mineUrl = b;
      loading = false;
    });
    return () => {
      live = false;
      for (const u of [gameUrl, mineUrl]) if (u) URL.revokeObjectURL(u);
      gameUrl = mineUrl = null;
    };
  });

  const css = $derived(editAsCss(edit ?? {}, size));

  function measured(e: Event) {
    const img = e.currentTarget as HTMLImageElement;
    if (!size) size = { w: img.naturalWidth, h: img.naturalHeight };
  }
</script>

<div class="preview" class:small>
  {#if kind === "link"}
    <div class="pair">
      <figure>
        <figcaption>The game's</figcaption>
        {#if gameUrl}<img src={gameUrl} alt={game} />{:else}<div class="none">{!game ? "Type or choose its name" : hasGame ? (loading ? "…" : "not in the game") : "Choose a game in the toolbar to see it"}</div>{/if}
      </figure>
      <figure>
        <figcaption>Yours</figcaption>
        {#if mineUrl}<img src={mineUrl} alt={mine} />{:else}<div class="none">{!mine ? "Type its name" : loading ? "…" : `not in assets yet: ${mine}`}</div>{/if}
      </figure>
    </div>
  {:else}
    <figure>
      <figcaption>The game's, edited</figcaption>
      {#if gameUrl}
        <div class="frame">
          <img src={gameUrl} alt={game} onload={measured}
               style="filter:{css.filter || 'none'};transform:{css.transform || 'none'};opacity:{css.opacity || 1};{css.viewBox ? `object-view-box:${css.viewBox};` : ''}" />
          {#if css.tint}<div class="tint" style="background:{css.tint}"></div>{/if}
          {#if mineUrl}<img class="layer" src={mineUrl} alt={edit?.layer ?? ""} style="opacity:{edit?.layer_opacity ?? 1}" />{/if}
        </div>
        <p class="note">Close to what the game shows, not exact: the game works the colours out its own way.</p>
      {:else}
        <div class="none">{!game ? "Type or choose its name" : hasGame ? (loading ? "…" : "not in the game") : "Choose a game in the toolbar to see it"}</div>
      {/if}
    </figure>
  {/if}
</div>

<style>
  .preview {
    background: var(--surface);
    border-radius: var(--radius-big);
    padding: var(--space-4);
    box-shadow: 0 1px 2px var(--shadow);
  }
  .pair {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--space-4);
  }
  figure {
    margin: 0;
  }
  figcaption {
    font-size: var(--size-label);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--accent);
    font-weight: 600;
    margin-bottom: var(--space-2);
  }
  img {
    display: block;
    max-width: 100%;
    max-height: 340px;
    background: repeating-conic-gradient(var(--sunken) 0 25%, var(--surface-2) 0 50%) 0 0 / 16px 16px;
  }
  .small {
    padding: var(--space-3);
    box-shadow: none;
    background: var(--sunken);
  }
  .small img {
    max-height: 200px;
    margin: 0 auto;
  }
  .small .none {
    min-height: 80px;
  }
  .frame {
    position: relative;
    display: inline-block;
    max-width: 100%;
  }
  .tint {
    position: absolute;
    inset: 0;
    mix-blend-mode: multiply;
    pointer-events: none;
  }
  .layer {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    background: none;
  }
  .none {
    display: grid;
    place-items: center;
    min-height: 120px;
    border: 1px dashed var(--border);
    border-radius: var(--radius);
    color: var(--muted);
    font-size: var(--size-small);
    padding: var(--space-3);
    text-align: center;
  }
  .note {
    margin: var(--space-2) 0 0;
    color: var(--faint);
    font-size: var(--size-small);
  }
</style>
