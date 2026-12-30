import assert from "node:assert/strict";
import test from "node:test";
import { getUserProfilePath } from "./profileRoute.js";

test("getUserProfilePath resolves self and teammate profile routes", () => {
  assert.equal(getUserProfilePath(null, "u1"), null);
  assert.equal(getUserProfilePath(undefined, "u1"), null);
  assert.equal(getUserProfilePath("u1", "u1"), "/profile");
  assert.equal(getUserProfilePath(42, "42"), "/profile");
  assert.equal(getUserProfilePath("u2", "u1"), "/profile/u2");
  assert.equal(getUserProfilePath("u2", null), "/profile/u2");
});
