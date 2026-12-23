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

static void hold_between_two_steps(void)
{
    struct step steps[] = { { 100, 520, 45 }, { 60, 580, 0 } };

    assert(plan_minutes(steps, 2) == 300 + 45 + 60);
}

int main(void)
{
    one_step();
    full_minutes();
    rounded_up();
    hold_between_two_steps();
    return 0;
}
