import { describe, it } from "node:test";
import assert from "node:assert/strict";

import { changeNote } from "../src/account.ts";
import { updateOrder, type Order } from "../src/orders.ts";
import { packBox } from "../src/packing.ts";
import { driverList, planRoute } from "../src/route.ts";

const order = (): Order => ({ id: "A7", customer: "ines", address: "Mill Lane 2", note: "", status: "placed" });

describe("orders", () => {
  it("refuses a new address once the box is packed", () => {
    const packed = order();
    packBox(packed, () => {});
    assert.throws(() => updateOrder(packed, { address: "Mill Lane 20" }), /confirmed/);
  });

  it("prints the label when the box is packed", () => {
    const labels: string[] = [];
    packBox(order(), (label) => labels.push(label));
    assert.deepEqual(labels, ["A7\nMill Lane 2"]);
  });

  it("lets customers change the note of their own order only", () => {
    const orders = [order()];
    changeNote(orders, "ines", "A7", "no leeks");
    assert.equal(orders[0].note, "no leeks");
    assert.throws(() => changeNote(orders, "paul", "A7", "more leeks"), /No such order/);
  });

  it("lists the stops for the driver", () => {
    assert.deepEqual(driverList(planRoute([order()])), ["1. Mill Lane 2 (A7)"]);
  });
});
