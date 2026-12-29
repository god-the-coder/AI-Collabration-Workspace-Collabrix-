import assert from "node:assert/strict";
import test from "node:test";
import { getRecentItems, QUICK_NAV_COMMANDS, recordRecentItem } from "./navigationHistory.js";

function createMemoryStorage() {
  const map = new Map();
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
  };
}

test("recordRecentItem deduplicates, orders most-recent first, and bounds list", () => {
  const store = createMemoryStorage();
  for (let i = 1; i <= 7; i++) {
    recordRecentItem(
      { id: `ws:${i}`, kind: "workspace", title: `Workspace ${i}`, to: `/workspaces/${i}` },
      store,
    );
  }
  recordRecentItem(
    { id: "ws:2", kind: "workspace", title: "Workspace 2", to: "/workspaces/2" },
    store,
  );

  const items = getRecentItems(5, store);
  assert.equal(items.length, 5);
  assert.equal(items[0].id, "ws:2");
  assert.equal(items[1].id, "ws:7");
  assert.ok(QUICK_NAV_COMMANDS.some((c) => c.to === "/tasks" && c.shortcut === "t"));
});
