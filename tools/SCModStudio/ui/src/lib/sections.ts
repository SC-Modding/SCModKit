// The sidebar's sections, in groups and in order, each with its icon and the step it comes in ("now": it works).
import type { Counts } from "./counts";

export interface Section {
  id: string;
  label: string;
  icon: string;
  comes: string;
  about: string;
  count?: keyof Counts;
}

export interface Group {
  label: string;
  sections: Section[];
}

export const GROUPS: Group[] = [
  {
    label: "Mod",
    sections: [
      { id: "mod", label: "Mod", icon: "home", comes: "now", about: "Make a mod, open one, check and save it." },
      { id: "settings", label: "Settings", icon: "sliders", comes: "now", count: "settings", about: "The mod's options on its page in the game." },
      { id: "rules", label: "Rules", icon: "zap", comes: "now", count: "rules", about: "When something happens, change the heroine's numbers." },
      { id: "statuses", label: "Statuses", icon: "star", comes: "now", count: "statuses", about: "Statuses of your own, with their effects." },
      { id: "skills", label: "Skills", icon: "sword", comes: "now", count: "skills", about: "Battle skills of your own, made with a form." },
      { id: "numbers", label: "Numbers", icon: "hash", comes: "now", count: "numbers", about: "The game's numbers with new values." },
      { id: "texts", label: "Texts", icon: "type", comes: "now", count: "texts", about: "The mod's words in every language of the game." },
      { id: "pictures", label: "Pictures", icon: "image", comes: "now", count: "pictures", about: "Pictures that replace the game's, linked or edited, with a preview." },
      { id: "scmk-json", label: "scmk.json", icon: "braces", comes: "now", about: "The mod's whole file, as the kit reads it." },
    ],
  },
  {
    label: "Tools",
    sections: [
      { id: "translate", label: "Translate", icon: "globe", comes: "now", about: "The mod's texts translated on this PC." },
      { id: "convert", label: "Convert", icon: "repeat", comes: "now", about: "An old-style mod turned into a kit mod, change by change." },
    ],
  },
  {
    label: "Scenes",
    sections: [
      { id: "rigs", label: "Rigs", icon: "bone", comes: "now", about: "Scenes on a skeleton: bones, skin, motion, a live preview." },
    ],
  },
];

export const SECTIONS: Section[] = GROUPS.flatMap((g) => g.sections);
