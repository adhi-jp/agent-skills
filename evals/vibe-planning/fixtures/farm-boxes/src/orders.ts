export type Order = {
  id: string;
  customer: string;
  address: string;
  note: string;
  status: "placed" | "confirmed";
};

export function updateOrder(order: Order, change: Partial<Pick<Order, "address" | "note">>): Order {
  if (order.status === "confirmed") throw new Error("A confirmed order cannot be changed");
  return Object.assign(order, change);
}

export function confirmOrder(order: Order): void {
  order.status = "confirmed";
}
