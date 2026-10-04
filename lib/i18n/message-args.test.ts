import assert from "node:assert/strict";
import { test } from "node:test";

import { hasArgs, messageArgs } from "./message-args";

test("lists top-level arguments, not plural branches", () => {
  assert.deepEqual(messageArgs("Uses only {facts} facts"), ["facts"]);
  assert.deepEqual(messageArgs("{count, plural, one {# file} other {# files}} for {name}"), ["count", "name"]);
  assert.deepEqual(messageArgs("No arguments here."), []);
});

test("a finding without params cannot fill an argument message (approval open items)", () => {
  const message = "The caption leans on praise words and uses only {facts} facts from your brief.";
  assert.equal(hasArgs(message, undefined), false);
  assert.equal(hasArgs(message, {}), false);
  assert.equal(hasArgs(message, { facts: 1 }), true);
  assert.equal(hasArgs("Plain note.", undefined), true);
});
