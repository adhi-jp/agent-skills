#include <assert.h>

#include "plan.h"

static void one_step(void)
{
    struct step steps[] = { { 100, 520, 0 } };

    assert(plan_minutes(steps, 1) == 300);
}

static void full_minutes(void)
{
    struct step steps[] = { { 90, 65, 0 }, { 70, 100, 0 } };

    assert(plan_minutes(steps, 2) == 30 + 30);
}

static void rounded_up(void)
{
    struct step steps[] = { { 70, 100, 0 } };

    assert(plan_minutes(steps, 1) == 69);
}

int main(void)
{
    one_step();
    full_minutes();
    rounded_up();
    return 0;
}
