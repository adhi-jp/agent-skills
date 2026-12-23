import { prices } from "./prices.js";

const GROUP = 10;

// What one passenger pays, in cents.
export function fare(route, age) {
  if (age < 6) return 0;
  if (age < 16) return prices[route] / 2;
  return prices[route];
}

// What everybody pays who travels together, in cents.
export function total(route, ages) {
  const sum = ages.reduce((cents, age) => cents + fare(route, age), 0);
  const paying = ages.filter((age) => age >= 6).length;
  if (paying > GROUP) return sum - sum / 10;
  return sum;
}
