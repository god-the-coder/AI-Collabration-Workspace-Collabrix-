import assert from "node:assert/strict";
import test from "node:test";
import { flattenSearchResults } from "./searchHelpers.js";

test("flattenSearchResults maps tasks, projects, workspaces, and users to routes", () => {
  const flat = flattenSearchResults({
    tasks: [
      { id: "t1", title: "Audit DB", workspace_name: "Eng", project_id: "p1", project_name: "Core", status: "TODO", priority: "HIGH" },
      { id: "t2", title: "Global Task", workspace_name: "Eng", project_id: null, status: "TODO" },
    ],
    projects: [{ id: "p1", name: "Core", workspace_name: "Eng", status: "ACTIVE" }],
    workspaces: [{ id: "w1", name: "Eng", slug: "eng", description: "" }],
    users: [{ id: "u1", username: "alice", full_name: "Alice Dev", email: "a@b.com", workspace_id: "w1" }],
  });

  assert.equal(flat.length, 5);
  assert.equal(flat[0].to, "/projects/p1/tasks");
  assert.equal(flat[1].to, "/tasks");
  assert.equal(flat[2].to, "/projects/p1");
  assert.equal(flat[3].to, "/workspaces/w1");
  assert.equal(flat[4].to, "/workspaces/w1/members");
});
