#include <stdio.h>

#include "clock.h"
#include "plan.h"

#define MOST 32

int main(int argc, char **argv)
{
    struct step steps[MOST];
    char line[80];
    char done[6];
    int count = 0;
    FILE *file;

    if (argc < 2 || argc > 3 || !(file = fopen(argv[1], "r"))) {
        fprintf(stderr, "usage: kiln-plan FIRING [START]\n");
        return 1;
    }
    while (count < MOST && fgets(line, sizeof line, file)) {
        if (!step_read(line, &steps[count])) {
            fprintf(stderr, "not a step: %s", line);
            return 1;
        }
        count++;
    }
    fclose(file);

    int minutes = plan_minutes(steps, count);
    printf("%d h %02d min\n", minutes / 60, minutes % 60);
    if (argc == 3) {
        if (!clock_after(argv[2], minutes, done)) {
            fprintf(stderr, "not a time: %s\n", argv[2]);
            return 1;
        }
        printf("done at %s\n", done);
    }
    return 0;
}
