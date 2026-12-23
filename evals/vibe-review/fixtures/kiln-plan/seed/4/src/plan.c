#include "plan.h"

#define START 20

int plan_minutes(const struct step *steps, int count)
{
    int at = START;
    int minutes = 0;

    for (int i = 0; i < count; i++) {
        int rate = steps[i].rate;

        minutes += ((steps[i].target - at) * 60 + rate - 1) / rate;
        at = steps[i].target;
        if (i + 1 < count)
            minutes += steps[i].hold;
    }
    return minutes;
}
