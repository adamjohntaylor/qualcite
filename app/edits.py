#!/usr/bin/env python3
"""edits.py - a turn corrected on the site, beside its recording
(docs/DESIGN.md section 15, "Editing a turn").

NOT BUILT YET (stage 4 of the build order). This file holds the two things
the site builder already asks for, so that the rest of version 2 does not
depend on it: no turn has a correction, and corrections add nothing to the
mark a site is built from.

When it is built: the researcher's wording, as typed, is kept in
<locked>/edits/ and shown on the site at once; it reaches the anonymised
project only after passing through the table by step 3's own function; an
edit that brings in a capitalised word the table does not know is held for a
decision in step 2.

Standard library only.
"""
import sys

sys.dont_write_bytecode = True

FOLDER = "edits"                                    # in the locked store


def reader(study, locked):
    """What restore.picture asks for each interview: {turn's time: {"text", "pieces"}}
    for the turns shown in the researcher's own wording. None: there are none yet."""
    return None


def stamp(locked):
    """One number for the corrections as they are now."""
    return ""
