import type { Order } from "./orders.ts";

export type Stop = { orderId: string; address: string };

/** Plans the stops for the next day; the result is saved for the driver's app. */
export function planRoute(orders: Order[]): Stop[] {
  return orders
    .map(({ id, address }) => ({ orderId: id, address }))
    .sort((a, b) => a.address.localeCompare(b.address));
}

/** What the driver's app shows. */
export function driverList(stops: Stop[]): string[] {
  return stops.map(({ orderId, address }, index) => `${index + 1}. ${address} (${orderId})`);
}
