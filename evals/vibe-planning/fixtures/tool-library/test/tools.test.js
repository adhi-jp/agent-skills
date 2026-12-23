import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";

import { deskList } from "../src/desk.js";
import { placeHold, releaseHold } from "../src/holds.js";
import { lend } from "../src/loans.js";
import { freeTools } from "../src/search.js";

const noon = new Date("2026-03-02T12:00:00Z");
let drill;
beforeEach(() => {
  drill = { id: 1, name: "Drill", loan: null, hold: null };
});

describe("tools", () => {
  it("keeps a reserved tool for the member who reserved it", () => {
    placeHold(drill, "Ruth", noon);
    assert.deepEqual(freeTools([drill]), []);
    assert.throws(() => placeHold(drill, "Piet", noon), /reserved/);
    assert.throws(() => lend(drill, "Piet", noon), /Reserved/);
    lend(drill, "Ruth", noon);
    assert.equal(drill.loan.member, "Ruth");
  });

  it("offers the tool again after the desk has released it", () => {
    placeHold(drill, "Ruth", noon);
    releaseHold(drill);
    assert.deepEqual(freeTools([drill]), ["Drill"]);
  });

  it("marks a loan overdue after 14 days", () => {
    lend(drill, "Ruth", noon);
    assert.deepEqual(deskList([drill], new Date("2026-03-16T12:00:00Z")), ["Drill: lent to Ruth"]);
    assert.deepEqual(deskList([drill], new Date("2026-03-16T12:00:01Z")), ["Drill: lent to Ruth, overdue"]);
  });
});
