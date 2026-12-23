import { confirmOrder, type Order } from "./orders.ts";

/** Called when the packer scans a finished box. */
export function packBox(order: Order, print: (label: string) => void): void {
  print(`${order.id}\n${order.address}`);
  confirmOrder(order);
}
