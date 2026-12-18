# The factory picture of the Workflow page

For Qualcite 3.6.5 onwards. Written 2026-12-18, when the picture was built at Adam's request
(`claude/Factory-UI-build-start-prompt.md` in the Project).

## What it is

A second way of showing where things stand on the Workflow page. The whole workflow is drawn as a
conveyor belt that winds down the page, through a station for each step and each part of the run.
It shows the same thing as the **Now** line and the bar in step 4, drawn from the same state.

The present page, *Words and bars*, is the default. Nothing changes for anyone who does not choose
the picture.

## Choosing it

1. Open **Settings** (top of the page).
2. In the card *How the Workflow page shows where things stand*, choose **Factory picture**.
   *Saved* shows at the foot of the window.
3. Open **Workflow**.

To go back, choose **Words and bars** in the same card.

The choice is a setting of **this computer**, for every project on it. It is kept in
`config\projects.json` in the Qualcite folder, and never in a project folder (it holds nothing
of a study). On another computer the page is *Words and bars* until it is chosen there too.

## What the picture shows

From the top:

| Row | Stations |
|---|---|
| 1 | **1 Zoom files** (a hopper), **2 Draft the table** and **3 Check the table** (each a workbench with a person at it) |
| 2 | **4 Build the project**: *the model*, *mishearings*, *apply*, *tidy* (right to left) |
| 3 | *twins*, *project*, *qdpx* |
| 4 | *site*, *report* (right to left) |

- **Steps 2 and 3 are workbenches, not machines.** They are your own judgement; the picture keeps
  them apart from what the computer does.
- **The wall.** The coral bands are the locked store, with real names; the green band holds
  anonymised copies only. The belt goes through a gate after *tidy* (tidying is done on the wording
  with real names, in the locked store) and through a second gate before *site* and *report* (the
  site and the run's record are kept in the locked store, with real names).
- **The optional cards are docks.** *AI Coding* and *AI Gatehouse* hang off *project*, on the
  anonymised side. *Export project as single package* hangs off *site*, and *The NVivo file with
  recordings* off *qdpx*; both are in the locked store and pink, because they hold real names.
- **Parcels are interviews**, by number only. While a part goes through the interviews, those
  still to do wait before its machine and those done stand after it, five at most on each side.
  The heading says how many in all. Rest the pointer on a parcel: *Interview 13 of 36*. No name.

## Colours, and what moves

The colours are the bar's:

| Looks like | Means |
|---|---|
| Amber, in full colour, its name in a pill | The part being done now |
| Red, in full colour | The run stopped here |
| Blue, in full colour, with a small marker above | This step needs you (for example *Draft the table* before the table exists, or *the model* when the run is to be started) |
| Half faded, with a green lamp | Finished |
| Faded most | Not reached |

**Motion is true.** The belt, the parcel in hand and the working machine move only while a part is
actually being done. A step that needs you is still: colour, the marker and the heading say so. A
finished, stopped or idle page has no motion at all.

- Where Windows is set to show fewer animations (*Settings, Accessibility, Visual effects,
  Animation effects* off), nothing moves at all, even during a run. Colour, lamps and the heading
  still say everything.
- Nothing moves while the browser tab is hidden.

## The heading

The heading of the picture is the **Now** line, with its *Go to* button. While a part goes through
the interviews, the line under it is the second bar's: *Interviews in this part: 12 of 36 finished.*

## Clicking

| Click | Opens |
|---|---|
| A machine of the run (*the model* to *site*) | The same panel as its segment of the bar, under the picture. Click again, or *close*, to shut it |
| *report* (once a run has ended) | The report of the last whole run, under the picture |
| *Zoom files*, *Draft the table*, *Check the table* | Its card, below |
| *AI Coding*, *AI Gatehouse*, *Export project as single package* | Its card, below |
| *The NVivo file with recordings* | Its part, under *qdpx* |

Each station is reached by the Tab key and opened by Enter, as the segments are. Resting the
pointer on a machine says what its segment says.

## One part by itself

As the bar shows it: that machine amber, the other parts of the run not done, and the report as it
stands.

## A narrow window

Where the window is too narrow for the picture's words to be read (the picture under 600 pixels
wide), the bars are shown in step 4 instead, as in *Words and bars*. Make the window wider and the
picture comes back.

## For whoever changes the program

- The setting: `model.Machine.display` and `set_display` (`app/model.py`), key `workflow_display`
  in `config/projects.json`; `GET` and `POST /api/display` (`app/qualcite.py`); the Settings card
  `#sd-card`.
- The picture: `fpPicture` (drawn once), `fpStates` (each station's state), `drawFactory` (called
  by `now()` and `drawRun()`), in `workPage` in `app/ui/app.js`. Styles and motion: the `fp-`
  rules at the end of `app/ui/app.css`.
- Nothing is a second source of truth: the run's stations come from `partStates()`, the report
  from `reportReady()`, steps 1 to 3 from what their cards' states are made of and from the Now
  line's step (`nowAt`).
- With the picture, the panels (`#stages`) are moved under it, and the bars stay in step 4,
  hidden: every id is where it was.
- Words: the band labels and the picture's description are `workflow.factory.*` in
  `app/ui/wording.txt`; steps 1 to 4 and the docks take their names from their cards' headings.
  The run's parts keep the run's own names. No word on the page names a machine (no *stamper*,
  *oven*); the metaphor is in the drawings only.
- Checks: `tests/browser_factory.py` (run by itself), `tests/test_app.py` (the setting).
