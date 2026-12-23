"use strict";

const test = require("node:test");
const assert = require("node:assert");
const { letter } = require("../src/letter");

test("1区画のお知らせ", () => {
  const plots = [{ id: "A3", size: "大", since: "2024-03-01" }];
  assert.strictEqual(
    letter("真壁宗一", plots, "2027-01"),
    ["真壁宗一 様", "2027年1月分の使用料のお知らせ", "区画　A3（大）", "金額　4,850円"].join("\n"),
  );
});
