import assert from "node:assert/strict";
import test from "node:test";
import {
  clearDraft,
  extractFieldErrors,
  isDraftDifferent,
  isDraftStale,
  readDraft,
  runValidators,
  validateEmail,
  validateMaxLength,
  validateMinLength,
  validateRequired,
  validateSlug,
  writeDraft,
} from "./formUtils.js";

function createMemoryStorage() {
  const map = new Map();
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: (k) => map.delete(k),
  };
}

test("validators catch invalid values and pass valid ones", () => {
  assert.equal(validateRequired("   ", "Title"), "Title is required.");
  assert.equal(validateRequired("Task A", "Title"), null);

  assert.equal(validateMinLength("ab", 3, "Name"), "Name must be at least 3 characters.");
  assert.equal(validateMinLength("abc", 3, "Name"), null);

  assert.equal(validateMaxLength("abcd", 3, "Code"), "Code must be at most 3 characters.");
  assert.equal(validateMaxLength("abc", 3, "Code"), null);

  assert.equal(validateEmail("not-an-email"), "Please enter a valid email address.");
  assert.equal(validateEmail("user@example.com"), null);

  assert.match(validateSlug("Bad Slug!"), /lowercase letters/);
  assert.equal(validateSlug("my-workspace-1"), null);

  const res = runValidators(
    { name: "", email: "bad" },
    {
      name: [(v) => validateRequired(v, "Name")],
      email: [(v) => validateEmail(v)],
    },
  );
  assert.equal(res.isValid, false);
  assert.deepEqual(res.errors, {
    name: "Name is required.",
    email: "Please enter a valid email address.",
  });
});

test("extractFieldErrors normalizes DRF field and form errors", () => {
  const drfErr = {
    response: {
      data: {
        errors: {
          title: ["Title is too short."],
          slug: "Slug already exists.",
        },
      },
    },
  };
  const out = extractFieldErrors(drfErr, "Fallback");
  assert.deepEqual(out.fieldErrors, {
    title: "Title is too short.",
    slug: "Slug already exists.",
  });
  assert.equal(out.formError, "Title is too short.");

  const detailErr = { response: { data: { detail: "Permission denied." } } };
  assert.equal(extractFieldErrors(detailErr, "Fallback").formError, "Permission denied.");
});

test("draft persistence, restoration, clearing, and stale conflict detection", () => {
  const storage = createMemoryStorage();
  const key = "collabrix:draft:task:42";

  const ok = writeDraft(
    key,
    { title: "Draft title", description: "Updated body" },
    { savedAt: 1000, serverUpdatedAt: "2026-12-29T10:00:00Z" },
    storage,
  );
  assert.equal(ok, true);

  const restored = readDraft(key, storage);
  assert.equal(restored.data.title, "Draft title");
  assert.equal(restored.serverUpdatedAt, "2026-12-29T10:00:00Z");

  assert.equal(isDraftStale(restored, "2026-12-29T10:00:00Z"), false);
  assert.equal(isDraftStale(restored, "2026-12-29T10:05:00Z"), true);

  assert.equal(
    isDraftDifferent(restored.data, { title: "Old", description: "Updated body" }, [
      "title",
      "description",
    ]),
    true,
  );
  assert.equal(
    isDraftDifferent(restored.data, { title: "Draft title", description: "Updated body" }, [
      "title",
      "description",
    ]),
    false,
  );

  clearDraft(key, storage);
  assert.equal(readDraft(key, storage), null);
});
