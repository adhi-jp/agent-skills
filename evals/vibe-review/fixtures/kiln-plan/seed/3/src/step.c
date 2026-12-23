#include <stdio.h>

#include "plan.h"

int step_read(const char *line, struct step *step)
{
    step->hold = 0;
    return sscanf(line, "%d %d %d", &step->rate, &step->target, &step->hold) >= 2
        && step->rate > 0 && step->hold >= 0;
}
