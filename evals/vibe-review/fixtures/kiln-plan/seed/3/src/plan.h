#ifndef PLAN_H
#define PLAN_H

struct step {
    int rate;   /* degrees an hour */
    int target; /* degrees at the end of the step */
    int hold;   /* minutes at the target, 0 if there is none */
};

/* Reads a line of a firing. Returns 0 if it is not a step. */
int step_read(const char *line, struct step *step);

/* The length of a firing in minutes. */
int plan_minutes(const struct step *steps, int count);

#endif
