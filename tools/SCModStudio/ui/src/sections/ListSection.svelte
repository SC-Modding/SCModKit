<script lang="ts">
  // Settings, Rules, Statuses, Skills, Numbers and Texts: one of the mod's lists, as the Mod Maker's tabs show it
  // (its columns, its Add buttons, its help line). Texts has the game's languages as tabs; Numbers can take the
  // game's names from a game index.
  import ListPanel from "../lib/ListPanel.svelte";
  import type { Row, Rows } from "../lib/lists";

  type Part = "settings" | "rules" | "statuses" | "skills" | "numbers" | "texts";

  let { part, rows, lang, langs, indexInfo, onlang, onadd, onedit, onremove, onmove, onindex }: {
    part: Part;
    rows: Rows | null;
    lang: string;
    langs: string[];
    indexInfo: string;
    onlang: (lang: string) => void;
    onadd: (kind: string) => void;
    onedit: (part: Part, row: Row) => void;
    onremove: (part: Part, row: Row) => Promise<void>;
    onmove: (part: Part, row: Row, by: number) => Promise<boolean>;
    onindex: () => void;
  } = $props();

  // the Mod Maker's tabs: columns, Add buttons, help (SCModMaker.pyw, build())
  const PARTS: Record<Part, { title: string; columns: string[]; adds: [string, string][]; help: string }> = {
    settings: {
      title: "Settings", columns: ["Kind", "Name", "Label", "Default"],
      adds: [["Switch", "toggle"], ["Slider", "slider"], ["Choice", "choice"], ["Heading", "section"], ["Note", "note"]],
      help: "Switches and sliders on the mod's page in the game (Modifications > your mod > Options).",
    },
    rules: {
      title: "Rules", columns: ["Rule"], adds: [["Rule", "rule"]],
      help: "When something happens in the game, change the heroine's numbers. A setting's value is written $name.",
    },
    statuses: {
      title: "Statuses", columns: ["Status"], adds: [["Status", "status"]],
      help: "Icons in her row that last some turns and can change her numbers each turn. Skills and rules give them.",
    },
    skills: {
      title: "Skills", columns: ["Skill"], adds: [["Skill", "skill"]],
      help: "Skills in her Willpower or Attack menu in battle: what they cost and what they do. Guide: docs/nocode/SKILLS_AND_STATUSES.md",
    },
    numbers: {
      title: "Numbers", columns: ["Name", "Value"], adds: [["Number", "number"]],
      help: "New values for the game's numbers. They are set when the game starts: changes need a restart.",
    },
    texts: {
      title: "Texts", columns: ["Key", "Text"], adds: [["Text", "text"]],
      help: "Change the game's own texts. Find a text's key with the in-game text finder (Make mods tab).",
    },
  };

  const look = $derived(PARTS[part]);
</script>

<div class="head">
  <h1>{look.title}</h1>
  {#if part === "texts"}
    <div class="langs" role="tablist">
      {#each langs as l (l)}
        <button role="tab" aria-selected={l === lang} class:on={l === lang} onclick={() => onlang(l)}>{l}</button>
      {/each}
    </div>
  {/if}
</div>
<p class="help">{look.help}</p>

{#if rows}
  <ListPanel columns={look.columns} rows={rows[part]} adds={look.adds} movable={!["numbers", "texts"].includes(part)}
             {onadd} onedit={(r) => onedit(part, r)} onremove={(r) => onremove(part, r)}
             onmove={(r, by) => onmove(part, r, by)}>
    {#if part === "numbers"}
      <button onclick={onindex}>Load a game index…</button>
      <span class="index">{indexInfo}</span>
    {/if}
  </ListPanel>
{:else}
  <p class="help">Open a mod or make one first.</p>
{/if}

<style>
  .head {
    display: flex;
    align-items: center;
    gap: var(--space-4);
    margin: 0 0 var(--space-2);
  }
  h1 {
    margin: 0;
    font-size: 20px;
    font-weight: 600;
  }
  .help {
    margin: 0 0 var(--space-4);
    color: var(--muted);
  }
  .langs {
    display: flex;
    gap: 2px;
    background: var(--sunken);
    border-radius: var(--radius);
    padding: 2px;
  }
  .langs button {
    border: none;
    background: transparent;
    padding: 3px var(--space-3);
  }
  .langs button.on {
    background: var(--surface);
    color: var(--accent);
  }
  .index {
    color: var(--faint);
    font-size: var(--size-small);
  }
</style>
