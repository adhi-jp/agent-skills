# Kennel dispenser

A small computer in the cat kennel opens the feeding boxes that hold the thyroid tablets. It is on all day; both `loop.tick` and `watch.check` are called once a minute with the current time.

- `rounds.json`: when the rounds are.
- `dispenser/loop.py`: gives a round. A cat that misses a round, or gets one twice, has to go to the vet.
- `dispenser/watch.py`: phones the person on call if a round has not been given when the clock shows one hour after the set time.
- `dispenser/panel.py`: the text on the panel next to the entrance, for visitors. Staff do not use it.

Tests: `python3 -m unittest discover tests`
