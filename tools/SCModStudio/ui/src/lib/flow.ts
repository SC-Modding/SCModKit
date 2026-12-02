// New and Open with unsaved changes: ask first. True when the step ran.
export async function guarded(dirty: boolean, ask: (question: string) => Promise<boolean>,
                              act: () => Promise<void>): Promise<boolean> {
  if (dirty && !(await ask("The mod has changes that aren't saved. Throw them away?"))) return false;
  await act();
  return true;
}

// Closing the Studio with unsaved changes: ask first. True when it may close.
export async function mayClose(dirty: boolean, ask: (question: string) => Promise<boolean>): Promise<boolean> {
  return !dirty || ask("The mod has changes that aren't saved. Close the Studio and throw them away?");
}
