#include <assert.h>

#include "plan.h"

int main(void)
{
    struct step step;

    assert(step_read("150 600\n", &step));
    assert(step.rate == 150);
    assert(step.target == 600);
    assert(!step_read("slowly\n", &step));
    return 0;
}
