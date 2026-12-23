# Farm boxes

Weekly vegetable boxes, ordered on the web page and delivered by van.

- 18:00: the route for the next day is planned (`src/route.ts`). The driver's app shows the planned stops.
- From 6:00: boxes are packed (`src/packing.ts`).
- 9:00: the van leaves.

`src/account.ts` is what customers see and do once they have signed in, `src/orders.ts` holds the orders. What the shop has to do is in `docs/requirements.md`. The present program replaced the old PHP shop in 2024.

Tests: `node --test`
