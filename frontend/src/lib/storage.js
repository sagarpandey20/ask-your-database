/** Keeps lists in this browser, so that they survive a page refresh. */

export const HISTORY = { key: "ask-your-database-history", maxItems: 20 };
export const SAVED = { key: "ask-your-database-saved", maxItems: 50 };

export function loadList({ key }) {
  try {
    const items = JSON.parse(localStorage.getItem(key));
    return Array.isArray(items) ? items : [];
  } catch {
    return []; // Storage is blocked or damaged. Start with an empty list.
  }
}

/** Keeps only the newest items and returns them. */
export function saveList({ key, maxItems }, items) {
  const newest = items.slice(0, maxItems);
  try {
    localStorage.setItem(key, JSON.stringify(newest));
  } catch {
    // Storage is full or blocked. The list still works until the page closes.
  }
  return newest;
}
