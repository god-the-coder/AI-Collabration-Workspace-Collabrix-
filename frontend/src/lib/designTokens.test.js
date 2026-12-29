import assert from "node:assert/strict";
import test from "node:test";
import { cn, DESIGN_TOKENS } from "./designTokens.js";

test("designTokens exports expected surface, typography, and tone tokens", () => {
  assert.ok(DESIGN_TOKENS.surface.card.includes("rounded-2xl"));
  assert.ok(DESIGN_TOKENS.tones.indigo.includes("text-indigo-700"));
  assert.equal(cn("px-3", null, undefined, "py-2"), "px-3 py-2");
});
