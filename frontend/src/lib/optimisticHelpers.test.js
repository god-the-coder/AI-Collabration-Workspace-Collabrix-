import assert from "node:assert/strict";
import test from "node:test";
import {
  applyMarkAllRead,
  applyMarkRead,
  applyRemoveNotification,
} from "./notificationOptimistic.js";

test("notification optimistic reducers update immutably", () => {
  const sample = [
    { id: "n1", unread: true },
    { id: "n2", unread: true },
  ];

  const afterOne = applyMarkRead(sample, "n1");
  assert.equal(afterOne[0].unread, false);
  assert.equal(afterOne[1].unread, true);
  assert.equal(sample[0].unread, true);

  const afterAll = applyMarkAllRead(sample);
  assert.deepEqual(
    afterAll.map((n) => n.unread),
    [false, false],
  );

  const afterRemove = applyRemoveNotification(sample, "n1");
  assert.deepEqual(
    afterRemove.map((n) => n.id),
    ["n2"],
  );
});
