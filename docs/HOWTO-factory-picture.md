# The factory picture of the Workflow page

For Qualcite 3.6.15 onwards. Written 2026-12-18, when the picture was built at Adam's request
(`claude/Factory-UI-build-start-prompt.md` in the Project).

## What it is

A second way of showing where things stand on the Workflow page. The whole workflow is drawn as a
conveyor belt, through a station for each step and each part of the run. Since 6.2.0 it is seen
from the side: four level belts, one under another, the parcels standing on them, and at the end of
each a lift (a frame with trays on a chain) that lowers the parcels to the belt below. Before
6.2.0 it was one belt that wound down the page.
It shows the same thing as the **Now** line and the bar in step 4, drawn from the same state.

Since 6.1.1 a computer where nothing has been chosen shows *Both, side by side*: the words and
bars with the picture beside them. Before that it was *Words and bars*. A choice already made on a
computer stays as it is.

Since 3.6.7 (Adam, 2026-12-19) the picture **takes the place of the cards**: with it chosen, the page
is the Now line and the picture, and nothing else until you click a station. It is **sized to fit the
window both ways**, so the whole of it is in view without scrolling, growing and shrinking with
the window.

## Choosing it

1. Open **Settings** (top of the page).
2. In the card *Workflow Page User Interface*, choose one of three:
   - **Words and bars**: the page as Qualcite came (the default before 6.1.1).
   - **Factory picture**: the picture alone; it takes the place of the cards (see *Clicking*).
   - **Both, side by side** (since 3.6.8; the default since 6.1.1): words and bars on the left of the window, the
     picture on the right, and the page as wide as the window. The picture stays in view
     while the left scrolls, and is sized to fit the window. Since 5.0.0 the picture's column
     is exactly as wide as the picture, so nothing is empty beside it, and the words and bars
     have the rest (two equal halves before that).
   *Saved* shows at the foot of the window.
3. Open **Workflow**.

The choice is a setting of **this computer**, for every project on it. It is kept in
`config\projects.json` in the Qualcite folder, and never in a project folder (it holds nothing
of a study). On another computer the page is *Both, side by side* until another is chosen there.

## Both, side by side

The left is the *Words and bars* page, whole: the Now line, the four steps, the bar of the
run and the optional cards. The right is the picture, without a heading of its own (the Now
line is on the left).

Since 5.0.0:

- **The cards and the picture end level.** With the cards closed, the foot of the last card is
  level with the foot of the picture, whatever the size of the window. The room is shared in
  balance: the space above and below a card's heading is the same as the space between two
  cards (8 to 30 pixels; in a very tall window the rest goes between the cards). With a card
  open the left is taller than the picture, so the cards keep their usual spacing and scroll.
- **Where your attention is, the picture shows it.** The station of the open card is drawn
  darker, with thicker lines, its name in bold. While the pointer or the keyboard is on
  another card, that card's station is, in its place. The other way about, the pointer on a
  station marks its card.
- **Step 4's card is the nine machines of the run.** With the card open they are all drawn
  darker. The pointer on one part of the bar (*tidy*, say) darkens that machine alone; so does
  a part you have pressed, until the pointer leaves the card, when it is all nine again.
  During a run the machine of the part being done is the dark one, from *the model* on. The two always say the same thing. A click on a station does what its
counterpart on the left does: a machine of the run opens its part's panel in step 4 (a second
click closes it), and a workbench, a dock or *4 Build the project* goes to its card.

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
  site and the run's record are kept in the locked store, with real names). Since 6.2.0 each gate
  stands round a lift, where the lift goes through the wall; a parcel changes colour part-way down.
- **The optional cards are docks.** *AI Coding* and *AI Gatehouse* hang off *project*, on the
  anonymised side. *Export project as single package* hangs off *site*, and *The NVivo file with
  recordings* off *qdpx*; both are in the locked store and edged in red-orange (pink before 5.0.0), because they hold real names.
- **Parcels are interviews**, by number only. While a part goes through the interviews, those
  still to do are before its machine, the last of them the one in hand, and those done are after
  it, eleven in all. The heading says how many in all. Rest the pointer on a parcel: *Interview 13
  of 36*. No name. Since 6.2.0 parcels run through every station that is at work. Where the
  station does not take the interviews one at a time (steps 1 to 3; *the model*, *qdpx* and
  *site*, which count their own steps) they carry no number and none is in hand: a parcel says how
  many transcripts came from Zoom, or how many interviews are in the project.

## Colours, and what moves

The colours are the bar's:

| Looks like | Means |
|---|---|
| Amber, in full colour, its name in a pill | The part being done now, or a step whose button is at work |
| Red, in full colour | The run stopped here |
| Blue, in full colour, with a small marker above | This step needs you (for example *Draft the table* before the table exists, or *the model* when the run is to be started) |
| Half faded, with a green lamp | Finished |
| Faded most | Not reached |

**Motion is true.** The belts, the lifts, the parcels and the working machine move only while a part is
actually being done. Since 6.2.0 the parcels run along the belt through the machine at work: each
fades away at the end of the stretch as a new one appears at its start, and one that reaches a lift
goes down it on a tray. The trays of all three lifts go down, each appearing beside the upper belt
as one disappears at the lower. The belt's tread, near black on a pale belt, runs at the parcels'
speed (`FP_SPEED`, a tray's space in two seconds). A step that needs you is still: colour, the marker and the heading say so. A
finished, stopped or idle page has no motion at all.

Since 3.6.13 to 3.6.15 the first three stations work too: *1 Zoom files* is amber, a sheet dropping
into its hopper, while files are added or the inbox is sorted; *2 Draft the table* while *Find the
names* or the local model's reading is under way; *3 Check the table* while the table is built. The
belt moves then as well.

- Where Windows is set to show fewer animations (*Settings, Accessibility, Visual effects,
  Animation effects* off), nothing moves at all, even during a run. Colour, lamps and the heading
  still say everything.
- Nothing moves while the browser tab is hidden.

## The heading

The heading of the picture is the **Now** line, with its *Go to* button. While a part goes through
the interviews, the line under it is the second bar's: *Interviews in this part: 12 of 36 finished.*

## Clicking

Every control is reached from the picture. A click shows one card under the picture, alone; a
second click on the same station closes it; a click on another station shows that card instead.

| Click | Shows |
|---|---|
| *Zoom files*, *Draft the table*, *Check the table* | Its card (step 1, 2 or 3), with its buttons and, in step 3, the list of suggestions |
| *4 Build the project* (the words over the run's machines) | Step 4's card, with *Start the run* |
| A machine of the run (*the model* to *site*) | Step 4's card, with that part's panel open, as a click on its segment does |
| *report* (once a run has ended) | Step 4's card, with the report of the last whole run |
| *AI Coding*, *AI Gatehouse*, *Export project as single package* | Its card |
| *The NVivo file with recordings* | Step 4's card, with that part open under *qdpx* |
| **Go to** on the Now line | The card it names |

Each station is reached by the Tab key and opened by Enter. Resting the pointer on a machine says
what its segment says. Notices (the locked store not yet confirmed, new files in the inbox) stand
above the picture, as before.

## One part by itself

As the bar shows it: that machine amber, the other parts of the run not done, and the report as it
stands.

## Any size of window

The picture is scaled to fit the window both ways: as wide as the page allows, and no taller than
the window below its heading. In a small window its words are small; it does not give way to
anything.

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
- With the picture (3.6.7) every card is on the page but hidden (`#main.fp-on .card.wf:not(.fp-open)`);
  `fpClick` and `fpShow` show one card (`.fp-open`); `goTo` shows the card it goes to unless called
  quietly; the bars stay in step 4, hidden. `fpFit` sets the picture's `max-height` to the window
  below its heading, on resize.
- Words: the band labels and the picture's description are `workflow.factory.*` in
  `app/ui/wording.txt`; steps 1 to 4 and the docks take their names from their cards' headings.
  The run's parts keep the run's own names. No word on the page names a machine (no *stamper*,
  *oven*); the metaphor is in the drawings only.
- Checks: `tests/browser_factory.py` (run by itself), `tests/test_app.py` (the setting).
