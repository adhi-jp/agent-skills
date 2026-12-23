#include <assert.h>
#include <string.h>

#include "clock.h"

int main(void)
{
    char out[6];

    assert(clock_after("18:30", 45, out) && strcmp(out, "19:15") == 0);
    assert(clock_after("18:30", 13 * 60, out) && strcmp(out, "07:30") == 0);
    assert(!clock_after("half past six", 45, out));
    return 0;
}
