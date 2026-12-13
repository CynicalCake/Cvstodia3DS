#ifndef CVSTODIA_ENCOUNTER_H
#define CVSTODIA_ENCOUNTER_H

#include "combat.h"

/* A provisional one-target fixture contains two whitespace-separated feet coordinates. */
bool encounter_read(FILE *file, const CvcoRoom *room, CvlyPoint *feet);

#endif
