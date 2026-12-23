import { updateOrder, type Order } from "./orders.ts";

function ownOrder(orders: Order[], customer: string, id: string): Order {
  const order = orders.find((candidate) => candidate.id === id && candidate.customer === customer);
  if (!order) throw new Error("No such order");
  return order;
}

export function showOrder(orders: Order[], customer: string, id: string): string {
  const { address, status } = ownOrder(orders, customer, id);
  return `${status === "confirmed" ? "Your box is packed" : "We have your order"}\n${address}`;
}

export function changeNote(orders: Order[], customer: string, id: string, note: string): void {
  updateOrder(ownOrder(orders, customer, id), { note });
}
