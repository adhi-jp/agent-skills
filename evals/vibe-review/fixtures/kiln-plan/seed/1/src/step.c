#include <stdio.h>

#include "plan.h"

int step_read(const char *line, struct step *step)
{
    return sscanf(line, "%d %d", &step->rate, &step->target) == 2
        && step->rate > 0;
}
