/**
 * Keeps lists in this browser, so that they survive a page refresh.
 * If the list is null, nothing is stored.
 */

export const HISTORY = { key: "ask-your-database-history", maxItems: 20 };
export const SAVED = { key: "ask-your-database-saved", maxItems: 50 };
const MAX_UNSAVED_ITEMS = 50;

export function loadList(list) {
  if (!list) return [];
  try {
    const items = JSON.parse(localStorage.getItem(list.key));
    return Array.isArray(items) ? items : [];
  } catch {
    return []; // Storage is blocked or damaged. Start with an empty list.
  }
}

/** Keeps only the newest items and returns them. */
export function saveList(list, items) {
  const newest = items.slice(0, list?.maxItems ?? MAX_UNSAVED_ITEMS);
  if (!list) return newest;
  try {
    localStorage.setItem(list.key, JSON.stringify(newest));
  } catch {
    // Storage is full or blocked. The list still works until the page closes.
  }
  return newest;
}
