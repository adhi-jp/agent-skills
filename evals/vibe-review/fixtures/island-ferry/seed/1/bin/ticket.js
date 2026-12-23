import { prices } from "../src/prices.js";
import { total } from "../src/fares.js";

const [route, ...ages] = process.argv.slice(2);
if (!Object.hasOwn(prices, route)) {
  console.error(`The routes are ${Object.keys(prices).join(", ")}.`);
  process.exit(1);
}
console.log((total(route, ages.map(Number)) / 100).toFixed(2));
