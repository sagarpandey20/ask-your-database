/** Saves earlier questions in this browser, so they survive a page refresh. */

const KEY = "ask-your-database-history";
const MAX_ENTRIES = 20;

export function loadHistory() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY));
    return Array.isArray(saved) ? saved : [];
  } catch {
    return []; // Storage is blocked or damaged. Start with an empty history.
  }
}

/** Keeps only the newest entries and returns them. */
export function saveHistory(entries) {
  const newest = entries.slice(0, MAX_ENTRIES);
  try {
    localStorage.setItem(KEY, JSON.stringify(newest));
  } catch {
    // Storage is full or blocked. The history still works until the page closes.
  }
  return newest;
}
