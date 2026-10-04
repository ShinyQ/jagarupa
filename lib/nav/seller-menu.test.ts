import assert from "node:assert/strict";
import { test } from "node:test";

import { isBottomNavHidden } from "./seller-menu";

test("the bottom nav steps aside on the Studio wizard only", () => {
  assert.equal(isBottomNavHidden("/app/studio"), true);
  assert.equal(isBottomNavHidden("/app/studio/"), true);
});

test("the bottom nav stays on Studio runs, replays and other routes", () => {
  assert.equal(isBottomNavHidden("/app/studio/runs/r-1"), false);
  assert.equal(isBottomNavHidden("/app/studio/replays"), false);
  assert.equal(isBottomNavHidden("/app"), false);
  assert.equal(isBottomNavHidden("/app/planner/new"), false);
});
