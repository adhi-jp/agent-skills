# kiln-plan

Works out how long the kiln of our studio needs for a firing.

A firing is a list of steps, one line for each. `150 600` means: heat by 150 degrees an
hour until the kiln has 600 degrees. A third number is a hold: `150 600 20` means that the
kiln then stays at 600 degrees for 20 minutes.

    cc -o kiln-plan src/*.c
    ./kiln-plan firings/bisque.txt 18:30

The second argument is the time at which the kiln is switched on; it can be left out.

The tests run with `sh tests/run.sh`, which needs nothing but a C compiler.

## Rules

- The kiln starts at 20 degrees, and a firing only goes up. Cooling is not planned.
- The time of a step is rounded up to a full minute.
- Every hold counts for the length of the firing, also the one of the last step: that is
  when the glaze melts.
- A firing has at most 32 steps.
