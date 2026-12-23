#include <assert.h>

#include "plan.h"

int main(void)
{
    struct step step;

    assert(step_read("150 600\n", &step));
    assert(step.rate == 150);
    assert(step.target == 600);
    assert(step.hold == 0);
    assert(!step_read("slowly\n", &step));

    assert(step_read("80 1060 20\n", &step));
    assert(step.target == 1060);
    assert(step.hold == 20);
    return 0;
}
