"use strict";

const test = require("node:test");
const assert = require("node:assert");
const { fee } = require("../src/fee");

test("小の区画1つは2,450円", () => {
  assert.strictEqual(fee(["小"]), 2450);
});

test("大の区画1つは4,850円", () => {
  assert.strictEqual(fee(["大"]), 4850);
});

test("月の途中からは半額で、10円未満は切り捨てる", () => {
  assert.strictEqual(fee(["大"], { half: true }), 2420);
});
