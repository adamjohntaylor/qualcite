# The Workflow page as a factory: two prototypes (2026-12-18)

**Prototypes only. Nothing here is part of Qualcite, and nothing in the program reads these files.**
They were drawn in a chat with Adam on 2026-12-18, while he explored showing the Workflow page as a
factory line, and saved here so that the session that builds the factory picture into Qualcite can
start from them. Open either file in a browser; each is a single page with no other file and nothing
fetched from anywhere.

**Built into Qualcite in 3.6.3 to 3.6.15 (2026-12-18 and 19):** `app/ui/app.js`,
`docs/HOWTO-factory-picture.md`, `docs/DESIGN-history.md` section 21. The faults listed below were put right in
the build. These pages are kept as they were drawn.

## The two files

| File | What it is | What it is for |
|---|---|---|
| `factory-workflow-states.html` | The belt and its twelve stations, always shown. The current stage is in colour with its label in a pill, finished stages are half-faded with a green lamp, stages not reached are faded most. A heading above the picture says what is happening. **Nothing moves unless a part of the run is being done.** Four buttons stand in for a real project: *Needs you: step 2*, *Run: tidy*, *Run stopped at qdpx*, *Run finished* | **The working model for the Workflow page** |
| `factory-help-running.html` | The same machines with every part running all the time, parcels flowing from Zoom files to the report, and the three optional cards as side docks (*Outside AI*, *Gatehouse*, *Bundle out*). Pause button and speed slider | A reference for an animated picture on Help or About. Not for the Workflow page: there, motion means work is being done |

## What the picture shows

- **The order of the work.** The belt runs back and forth down the page: 1 Zoom files, 2 Draft the
  table, 3 Check the table, then the nine segments of the run's bar in their order (the model,
  mishearings, apply, tidy, twins, project, qdpx, site, report).
- **The wall.** The top half is the locked store (real names, coral), the bottom half the anonymised
  side (teal). The belt passes through a gate in the wall just after *apply*, and a parcel turns from
  coral to teal under the stamper.
- **Each station is a machine the belt runs through** (three-quarter view: roof, side wall, tunnel).
  Hopper (Zoom files), magnifying glass (Draft), tick (Check), gears (the model), ear trumpet
  (mishearings), stamper (apply), rotating brush (tidy), photocopier (twins, closed), oven (project,
  closed), crate (qdpx), screen (site), printer (report). Parcels disappear into the two closed
  machines and come out the other side.
- **Parcels are interviews.** In the states prototype the queue before the working machine is the
  interviews still to do, the stack after it those done.

## Known faults in both (put right in the build)

1. **Steps 2 and 3 are drawn as machines.** They are the researcher's own work. Decided: a workbench
   with a person, not a machine, so the picture keeps human decisions apart from what the computer does.
2. **The bundle's spur runs off the anonymised end of the belt** (running prototype). A bundle, and
   the NVivo file with recordings, come from the locked store. The spur must run back through the wall
   and be marked as real names.
3. **The colours are the chat's, not Qualcite's.** The `c-gray`, `c-blue` ... classes and the
   variables at the top of each file were written so these pages stand alone. Qualcite's own
   `app.css` has none of them. Keep the drawings and the behaviour; draw them again in Qualcite's styles.
4. **Light mode only.**
5. **The labels are the earlier ones.** Step 4's heading is now *Build the project* (`wording.txt`,
   changed by Adam on 2026-12-18); the run's part names are unchanged.

## Where this is taken further

The design settled with Adam, and the brief for the session that builds it, are in the Qualcite
Project's knowledge: `claude/Factory-UI-build-start-prompt.md`.
