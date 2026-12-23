#ifndef CLOCK_H
#define CLOCK_H

/* Writes the time `minutes` after `start` ("18:30") to `out`, on a clock of 24 hours.
   Returns 0 if `start` is not a time. */
int clock_after(const char *start, int minutes, char out[6]);

#endif
