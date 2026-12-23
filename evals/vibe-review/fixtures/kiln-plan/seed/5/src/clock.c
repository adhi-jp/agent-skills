#include <stdio.h>

#include "clock.h"

int clock_after(const char *start, int minutes, char out[6])
{
    unsigned hour, minute, end;

    if (sscanf(start, "%2u:%2u", &hour, &minute) != 2 || hour > 23 || minute > 59)
        return 0;
    end = (hour * 60 + minute + (unsigned) minutes) % (24 * 60);
    snprintf(out, 6, "%02u:%02u", end / 60, end % 60);
    return 1;
}
