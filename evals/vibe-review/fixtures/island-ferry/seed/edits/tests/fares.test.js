import { test } from "node:test";
import assert from "node:assert/strict";
import { prices } from "../src/prices.js";
import { fare, total } from "../src/fares.js";

test("children under 6 travel free", () => {
  assert.equal(fare("north", 5), 0);
});

test("children from 6 to 15 pay half", () => {
  assert.equal(fare("north", 6), prices.north / 2);
  assert.equal(fare("north", 15), prices.north / 2);
  assert.equal(fare("north", 16), prices.north);
});

test("a family pays for each of its members", () => {
  assert.equal(total("south", [41, 38, 9, 4]), prices.south * 2.5);
});

test("a group of twelve gets one tenth off", () => {
  assert.equal(total("north", Array(12).fill(30)), (prices.north * 12 * 9) / 10);
});

test("free children do not make a group", () => {
  assert.equal(total("north", [...Array(9).fill(30), 3, 4, 5]), prices.north * 9);
});
