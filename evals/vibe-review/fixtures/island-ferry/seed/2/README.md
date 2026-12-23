# island-ferry

Works out what people pay who travel together, for the ticket window of our ferry.

    node bin/ticket.js north 41 38 9 4

prints the amount for four passengers of these ages on the north route. The tests run
with `node --test`.

## Rules

- An adult pays the price of the route in `src/prices.js`. The island council sets
  the prices once a year. They are in cents, and always a multiple of 20.
- Children under 6 travel free. Children from 6 to 15 pay half.
- A group of 10 or more paying passengers gets one tenth off the whole amount.
  Children who travel free do not count.
