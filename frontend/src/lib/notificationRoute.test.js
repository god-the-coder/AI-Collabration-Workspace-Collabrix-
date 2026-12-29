import assert from "node:assert/strict";
import test from "node:test";
import { getNotificationRoute } from "./notificationRoute.js";

test("getNotificationRoute maps notification targets to app routes", () => {
  assert.equal(
    getNotificationRoute({ targetType: "PROJECT", targetId: "p1" }),
    "/projects/p1",
  );
  assert.equal(getNotificationRoute({ targetType: "TASK", targetId: "t1" }), "/tasks");
  assert.equal(
    getNotificationRoute({ targetType: "MESSAGE", workspaceId: "w1" }),
    "/workspaces/w1/chat",
  );
  assert.equal(getNotificationRoute({ targetType: "INVITATION", targetId: "i1" }), null);
  assert.equal(getNotificationRoute({ workspaceId: "w2" }), "/workspaces/w2");
});
