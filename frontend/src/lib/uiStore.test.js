import assert from "node:assert/strict";
import test from "node:test";
import useUIStore from "../store/uiStore.js";

test("uiStore openSidebar, closeSidebar, and toggleSidebar update sidebarOpen", () => {
  useUIStore.setState({ sidebarOpen: false });
  assert.equal(useUIStore.getState().sidebarOpen, false);

  useUIStore.getState().openSidebar();
  assert.equal(useUIStore.getState().sidebarOpen, true);

  useUIStore.getState().closeSidebar();
  assert.equal(useUIStore.getState().sidebarOpen, false);

  useUIStore.getState().toggleSidebar();
  assert.equal(useUIStore.getState().sidebarOpen, true);
});
