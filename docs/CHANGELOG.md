# Qualcite: what changed in each version

This document lists what changed for someone who uses Qualcite, version by version, newest first. Each entry says what is new, what behaves differently, and what you need to do, if anything. The full record kept while Qualcite was built (why each change was made, how it was checked, and the names of the code it touched) is in the repository as `docs/archive/2026-12-24_CHANGELOG.md`; it is not in the release zip.

How to read it:

- **Names on the pages.** An entry uses the names the pages had in its own version. Since then some have changed: the card *Coding by an outside AI* is now *AI Coding*, *Gatehouse* is *AI Gatehouse*, the card that writes a package is *Export the project*, step 4 (*The run*) is headed *Build the project*, a *bundle* is a *package*, an anonymised *twin* is an *anonymised copy*, and "the model on this computer" is *the local model*.
- **Step numbers.** Since 3.1.0 the Workflow page has four steps: 1 *Zoom files*, 2 *Draft the table*, 3 *Check the table*, 4 *Build the project*. Entries before 3.1.0 describe the steps by name where they can; a step number in them is the number of its day.
- **Commands.** A command such as `qualcite.py codes` is typed in a terminal in Qualcite's folder, as `py -3 -B app\qualcite.py codes "the project folder"`. Help gives each in full.

## Version 6

- 6.6.0 (2026-12-25): **The link *Check latest version* is on the Projects page**, the page Qualcite opens with, above the list of projects. An update is of the program and not of a project, so no project need be open to make one. The Settings page has a line that points to it. Help and the how-to say where it is. In versions 6.5.0 to 6.5.3 the link is the first thing on the Settings page of a project: press it there once to come to this version.
- 6.5.3 (2026-12-25): **A clearer message from *Check latest version*.** Where the program files in the Qualcite folder were changed while Qualcite was open (a copy kept with git, brought up to date in the meantime), the link said only that the updater gave no answer. It now says that the files are already the newer version and that Qualcite should be closed and started again.
- 6.5.2 (2026-12-25): **Each section of Help ends with a link, *Back to top*, at the right**, above the line that divides it from the next section. The words are in `wording.txt`.
- 6.5.1 (2026-12-24): **An ethics pack for researchers, and how to cite Qualcite.** Nothing in how Qualcite works has changed.
  - **`docs/ethics/ETHICS-PACK.md`** is new. It is for a researcher who has to describe Qualcite to a Human Research Ethics Committee: paragraphs to adapt for the application, the data management plan and the participant information statement; answers to the eight questions of NHMRC's guide for research involving AI; what to call the anonymised copies (coded, not de-identified); the evidence on how well the anonymisation works, measured on an invented study, and what it misses; a way to check a sample of your own study and report it; and a plain list of what Qualcite does not do.
  - **How to cite Qualcite** is in `README.md`, in the pack, and in a new file, `CITATION.cff`: Taylor, A. J. (2026). *Qualcite: A research tool for qualitative researchers* [Software]. The University of Melbourne. https://doi.org/10.26188/35471080
  - **Help** has a new section, *Ethics applications, and citing Qualcite*: where the ethics pack is, a link to it on GitHub, and the citation. The two links open in your browser.
  - **What you need to do:** nothing. A copy at 6.5.0 takes this version from its Settings page: *Check latest version*, then *Update available*.

- 6.5.0 (2026-12-24): **Qualcite can check for a newer version and install it, from the Settings page.** The first thing on the Settings page, above the cards, is the link *Check latest version*.
  - **The first press checks.** Qualcite asks GitHub, where it is published, which version is the latest, and says beside the link whether you have it. **The second press updates:** where a newer version is published the link reads *Update available*, with both numbers and a link to what has changed. Press it again and Qualcite downloads that version, checks that the download is the file GitHub published, closes, puts the new program files in place in the same folder, and opens again by itself.
  - **Qualcite contacts GitHub only when you press the link.** It never checks by itself. A check sends the question and nothing else. GitHub sees this computer's internet address, as any website does. No research data is sent. This is the one thing Qualcite's own program files ask of the internet; it is done by a small separate program (the folder `updater`), and the main program still connects to nothing but the local model.
  - **Nothing of yours is touched:** not a project folder, a locked store, the `config` folder (so Qualcite still knows your projects afterwards), Gatehouse's settings or the local model. The program files of the version you had are kept in a dated folder in `updates`, in the Qualcite folder.
  - **If an update fails, the version you had is put back and started,** and a box says so. If the computer is turned off in the middle, the version you had is put back the next time you start Qualcite.
  - **If you had changed `wording.txt` or `help.txt`,** the new version's file goes in, yours is kept in that dated folder, and you are told where.
  - **An update is not made while Qualcite is working, or while Gatehouse or a built site is open.** The link says what to finish or close first.
  - **What you need to do:** nothing, from this version on. **A copy of version 6.4.3 or earlier has no link:** bring it to this version once by hand, as `docs/HOWTO-setup.md` describes under *A newer release*. A new note, `docs/HOWTO-update.md`, describes the link in full, including what to tell whoever looks after the network.
  - On a network whose proxy is set only by an automatic configuration script, the link cannot reach GitHub and says so; update by hand there.

- 6.4.3 (2026-12-24): **The AI you use by copy and paste is called *Outside AI* until you name it.** It was called *Spark*, one university's service. The name is set on the Settings page and is a name only: Qualcite never contacts that AI.
  - **If you relied on the name *Spark* without ever setting it:** type it on the Settings page, card *This project*, or codings brought back by copy and paste from now on are recorded under *Outside AI (auto)*. Codings already recorded keep the name they have. A project where a name was set is not affected.
  - The privacy impact assessment in `docs/security/` is brought up to date for what changed in 6.4.1.

- 6.4.2 (2026-12-24): **The documents rewritten for a reader who was not there while Qualcite was built.** Nothing in how Qualcite works has changed.
  - Every document in the release was checked against the program and rewritten: `README.md`, the how-to notes in `docs/`, the design (`docs/DESIGN.md`, now a description of Qualcite as it is), this changelog, the security documents in `docs/security/` (the privacy impact assessment is unchanged), Help, and the notes beside the pipeline and the prompts.
  - Where a document no longer matched the program it was corrected. Examples: *Open Gatehouse* opens a window of its own, not a tab; the card that writes a package is *Export the project*; an address typed into a browser no longer opens Qualcite.
  - The pop-ups and Help no longer speak of one person's computers: "this laptop" and "both computers" are gone. Two messages of the program now say *AI Coding*, the card's name, where they said *Coding by an outside AI*.

- 6.4.1 (2026-12-24): **Qualcite opens again. Version 6.4.0 should not be used: 6.4.1 replaces it.** In 6.4.0 Qualcite's own window was shut out at every start but the first on a computer, with the message *Something else on this computer used the way in before this window did*. Nothing else had. Microsoft Edge, started in a profile it has used before, loads its start address a second time a moment later, and 6.4.0 took that second load for another program.
  - The address Qualcite opens its window at now sends the window on, once, to a page that may be loaded again for 20 seconds. The window opens at every start.
  - Gatehouse's page had the same fault and is repaired in the same way. A built site did not have it.
  - Everything else is as 6.4.0 made it: see the next entry.

- 6.4.0 (2026-12-24): **Qualcite, a built site and Gatehouse each open only in the window they open for themselves.** Six changes made after a security test of 6.3.1 on an invented study; what was tested, and what was not, is in `docs/security/`. **Do not use 6.4.0: a fault in it shut Qualcite's own window out (see 6.4.1).** These changes narrow what another program or another website on the same computer can reach. They do not protect against a program running under your own Windows account, which can read your files whatever Qualcite does.
  - **Start each one in its usual way, and only so.** Qualcite: `Qualcite.cmd` or the Desktop shortcut. A site: `Open-site.cmd` or *Open the site*. Gatehouse: *Open Gatehouse*. **A bookmark or a typed address no longer opens any of them**: a page says how to open it instead. If a window is lost while its program is running, open it again the same way. F5 works as before. The address printed by `Qualcite.cmd console` works once; Enter in the blue window opens it again. A package, and a site's pages opened from disk, are as they were.
  - **A built site gives its pages to its own window only.** A site holds real names. Before, its program gave any page, and the Search page's file with every interview in it, to anything on the computer that asked. Now no page, recording or file is given except to the browser the site's own program opened. If something else gets in first, the site moves to a new address and says so.
  - **Qualcite gives its key only to its own window.** The key opens step 3's list, which shows wording from the raw transcripts, and the folder picker. Gatehouse's page is let in the same way: its key lets a dialogue be sent, which spends your credit.
  - **Another website cannot load or frame a page** of Qualcite, a site or Gatehouse, and none of their pages fetches anything from elsewhere.
  - **A name typed on the site is replaced before it reaches the project.** A code's name, its description and a note on a coding are typed where the interviews are read with real names, and were kept as typed in the project file, the `.qdpx` and the AI export. Each now goes through the Anonymisation Table first, as a corrected turn does, and the page says so in one line when a name was replaced. *Write the AI export* does the same for what was typed before and says how many it changed; the codebook as it was is kept in the locked store. Where two codes would be left with one name the change is refused. **Only what the table holds is replaced: a name it does not hold stays as typed.** Earlier copies of the project file in the project folder's `backups` still hold whatever was typed before.
  - **The project file cannot point outside the project folder.** A project file changed so that its list of interviews names a file elsewhere is refused, and so is a file in the project folder that is a link or is also a file somewhere else. The refusal names the interview and says that the file has been changed by something other than Qualcite; nothing is written. Gatehouse is not started on a linked folder.
  - **Gatehouse forgets the API key when the provider or the address changes.** Type the key again after such a change. The Settings card shows in red when and from what the address was changed, until a key is next saved. A change of model keeps the key.
  - A pasted answer nested thousands deep is refused in plain words, where it gave an error.

- 6.3.1 (2026-12-23): **A built site, and so a package, no longer carries the licence.** The last line of its footer still ends *© Adam J. Taylor, Version n.n.n*, as plain words and not a link. Qualcite's and Gatehouse's own footers, and `LICENSE`, are unchanged. A site built earlier keeps the link until it is built again; a package already written keeps it.

- 6.3.0 (2026-12-21): **Two buttons at the top of every page of Qualcite, - and +, make the page smaller or larger**, from 50% to 200% in a browser's steps. The size is kept on this computer and is there when Qualcite is opened again. Where the window's own zoom (Ctrl with - or +) is used as well, the two multiply. The factory picture still fits the window at every size. Gatehouse's page and built sites have no such buttons.

- 6.2.1 (2026-12-21): The card *AI Gatehouse* on the Workflow page shows its sub-heading after its name, as the other optional cards do. The sub-heading was already in `app/ui/wording.txt` and was not shown.

- 6.2.0 (2026-12-21): **The factory picture's belt is seen from the side, and the parcels move.** Four level belts stand one under another, with a lift at each corner that lowers the parcels on trays. Parcels run through every station that is at work, and the lifts' trays go down, only while something is being done; nothing moves while the tab is hidden or where the computer asks for reduced motion. Nothing in how the workflow works has changed, and every station, colour and click is as it was.

- 6.1.1 (2026-12-21): A computer on which no choice has been made shows the Workflow page as *Both, side by side*: the words and bars on the left, the factory picture on the right. A choice already made on a computer is kept. *Words and bars* is one click away on the Settings page, card *Workflow Page User Interface*.

- 6.1.0 (2026-12-20): **A built site opens in a window of its own, as Qualcite does; and a fault that kept the local model from starting on a new Windows is put right.**
  - **The site's window.** `Open-site.cmd`, and so *Open the site*, opens the site maximised in a window with no tabs and no address bar, and no console window. Closing the window stops the site's program, never in the middle of a change a page has asked for. A second start brings the open window forward. A link to a website opens in your browser. Where Microsoft Edge is not found, the site opens in the browser with a small box that stops it. `Open-site.cmd console` starts it as before. **A site built before 6.1.0 keeps its old `Open-site.cmd` until it is built again.**
  - **The local model on a new Windows.** On a Windows without Microsoft's Visual C++ runtime the model server could not start, and `Setup.cmd` did not say so. Setup now puts Microsoft's three files beside the model server where they are missing: nothing is installed into Windows and no administrator is needed. Setup ends by starting the model once, so a model that cannot start is found then and not at the first run. A server that lacks a file of Windows is now reported at once in plain words, where Qualcite used to wait five minutes.
  - **A package's shortcut opens maximised** also where Edge was already running. A package written before 6.1.0 keeps its old `LAUNCH.cmd`: write the package again.
  - Find (Ctrl+F), zoom, print (Ctrl+P) and back (Alt+Left) work in Qualcite's window.

- 6.0.0 (2026-12-20): **Qualcite opens in a window of its own, like a program, and not in a tab of the browser.** Underneath it is what it was: a program on this computer serving pages to this computer only.
  - **The window.** `Qualcite.cmd`, and so the Desktop shortcut, opens Qualcite maximised in Microsoft Edge's app mode: a window titled *Qualcite*, with no tabs, no address bar and no console window. The window has an Edge profile of its own, which does not sign in or synchronise.
  - **Closing the window stops Qualcite**, and a Gatehouse it started. It never stops while it is working (a draft, a run, a package being written): it goes on with no window and stops when the work is done.
  - **Starting Qualcite while it is running** brings its window to the front, or opens it again.
  - **Gatehouse opens the same way**, in a window titled *Qualcite: Gatehouse*. Qualcite stops when both windows are closed.
  - **A link to a website** opens in your own browser.
  - **Where Edge is not found**, Qualcite opens in the browser as before, with a small box that stops it when OK is clicked. `Qualcite.cmd console` starts it as before 6.0.0: the blue window, and Qualcite in the browser.
  - **A package's shortcut** opens the package in such a window too.

## Version 5

- 5.0.3 (2026-12-20): In the factory picture the two gates stand with the belt in their middle.
- 5.0.2 (2026-12-20): In the factory picture the box for the package's card carries that card's icon.
- 5.0.1 (2026-12-20): In the factory picture the boxes *AI Coding* and *AI Gatehouse* carry their cards' icons.
- 5.0.0 (2026-12-20): **The look of Qualcite's pages gone through as one piece, and the Settings card *The local model* rebuilt.** Nothing the workflow does has changed. Built sites are not changed.
  - **The look.** White cards on a light grey page. Blue for what is pressed; green, amber and red only for how a thing stands. The four numbered steps are white, not light green, and the optional cards are white with a stripe down the left and their words on a tinted chip. Gatehouse's page the same.
  - **The factory picture** is in the page's colours. Side by side, its column is as wide as the picture, the cards and the picture end level, and the station of the card in hand is drawn darker with thicker lines.
  - **Settings, *The local model*.** The card says *Ready*, *Running now* or *Not ready*, and how the last use went. **Test the model now** starts the server, makes four checks (it answers, it takes Qualcite's key, it refuses a request without the key, it is the model Qualcite was measured with) and stops it again. The technical lines are under a fold.

## Version 4

- 4.2.9 (2026-12-20): **The ethics approval reference is entered once, on the Settings page (card *This project*), and kept with the project.** The package's card shows it and cannot be typed in; while none is entered it says where to enter it. No package is written without it. *Who may hold this copy* is still typed for each package. On the command line, `bundle --approval` is optional and gives another reference for one package.
- 4.2.8 (2026-12-20): A built site's footer is three lines: *Real names used. Not to be shared. Built by Qualcite on <date>...*; the line on generative AI; and *A <project> project qualitative research site generated by Qualcite, © Adam J. Taylor, Version n.n.n*.
- 4.2.7 (2026-12-20): The first line of a built site's footer starts with the words on real names, not with the site's title.
- 4.2.6 (2026-12-20): The footer of every built site has a line of its own: *No personal names or personal information were sent to or shared with any generative AI outside the researcher's own computer in the making of this resource.*
- 4.2.5 (2026-12-19): The footer of every built site names the project and says the site was generated by Qualcite.
- 4.2.4 (2026-12-19): **`Setup.cmd` was run in full on a clean Windows with no Python, and one fault in it put right:** a second run in the same window fetched ffmpeg again. The Python step now says that it can take several minutes with nothing shown.
- 4.2.3 (2026-12-19): Every row on step 3's list of suggestions is the local model's. A file of suggestions from a second look by an outside AI, written by versions before 3, is no longer read.
- 4.2.2 (2026-12-19): An interview is built from its anonymised copy, or from Zoom's turns where it has none, and from nothing else. **A fault put right:** a project whose settings still held a "skip" from before version 3 was built from Zoom's turns at every run, whatever anonymised copies it had. `qualcite.py status` says how many interviews are built each way.
- 4.2.1 (2026-12-19): Code that no page reached is removed (tidying by an outside AI, and the pages Qualcite had before 1.0.0). Nothing on any page, in a project or on a site changes. The commands `tidy-prepare` and `tidy-check` are gone.
- 4.2.0 (2026-12-19): **The folder for Gatehouse's settings and API key can be chosen for each computer.** Until now it was `O:\Qualcite-gatehouse` and nothing else, so a computer with no drive O: could not use Gatehouse. On the Settings page, card *Gatehouse: the outside AI*: *Keep them in another folder on this computer*. The folder may not be inside Qualcite's folder, a project folder or a locked store. Nothing is moved or copied when the folder changes: save the key again if the new folder has none.
- 4.1.2 (2026-12-19): Three faults in `Setup.cmd` put right: drive O: is mapped correctly where the OneDrive folder's name has an accented letter; a second run recognises O: as OneDrive on such a computer; and whatever stops the setup is said in one plain line.
- 4.1.1 (2026-12-19): The documents and Help are brought up to date with the program and use the pages' own words. The pages say *package* where their sentences said *bundle* (the command `bundle` and the file `bundle.json` keep their names). With the factory picture alone, notices stand above the picture.
- 4.1.0 (2026-12-19): **`Setup.cmd` sets a new Windows computer up to run Qualcite**, from a release zip, with no administrator rights: Python, its two add-ons, the model server and the language model (each checked against its fingerprint), ffmpeg, Qualcite's settings, drive O: for Gatehouse, and a Desktop shortcut. It refuses to run from inside OneDrive, is safe to run again, and carries a download on from where it stopped. See `docs/HOWTO-setup.md`.
- 4.0.2 (2026-12-19): **Each version is published on GitHub as a release with a zip attached**: the program, its how-to notes, the licence and the researcher's tools, without the checks and the development notes. Nothing in the program changed.
- 4.0.1 (2026-12-19): The licence link in the footer opens in a new window.
- 4.0.0 (2026-12-19): **Qualcite carries its licence.** `LICENSE` in the top folder holds the full text of the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International licence (CC BY-NC-SA 4.0), and `README.md` has a *Licence* section. Nothing in the program changed.

## Version 3

Version 3 is the design Qualcite has now: the Anonymisation Table is drafted and the wording tidied by a language model on the researcher's own computer, anonymised copies are made afterwards, and an outside AI is given only those copies.

- 3.6.15 (2026-12-19): In the factory picture step 1's station is amber and moving while Zoom files are added or the inbox is sorted.
- 3.6.14 (2026-12-19): In the factory picture step 2's workbench is amber and moving while *Find the names* is under way.
- 3.6.13 (2026-12-19): In the factory picture step 3's workbench is amber and moving while the table is built.
- 3.6.12 (2026-12-19): In the factory picture a click on the drawing of a workbench (steps 2 and 3) opens its card, as a click on its name did.
- 3.6.11 (2026-12-19): **On the Workflow page one card is open at a time.** Opening a card by any means closes the others, and the page opens with only the next step's card open. *Expand all* opens every card and everything inside it; *Collapse all* closes them all.
- 3.6.10 (2026-12-19): The factory picture is a little wider on the left, so that its top-left gate is drawn whole.
- 3.6.9 (2026-12-19): The factory picture's top-left gate is drawn as its bottom-right one.
- 3.6.8 (2026-12-19): **A third way of showing the Workflow page: *Both, side by side*.** The page is as wide as the window, with the words and bars on the left and the factory picture on the right, kept in view and fitted to the window. A click on a station does what its counterpart on the left does.
- 3.6.7 (2026-12-19): With *Factory picture* chosen, the picture fits the window both ways and takes the place of the cards: a click on a station shows its card alone under the picture, and a second click closes it.
- 3.6.6 (2026-12-19): Nothing in the program changed (the checks run by developers take about half as long).
- 3.6.5 (2026-12-18): **The factory picture moves, and only while something is being done**: the belt, the parcel in hand and the station at work. Nothing moves while the tab is hidden, and nothing at all where the computer asks for reduced motion. Help has a section *The factory picture*; see also `docs/HOWTO-factory-picture.md`.
- 3.6.4 (2026-12-18): **The factory picture is drawn**: the whole workflow as twelve stations on a belt, steps 2 and 3 as workbenches, the eight parts of the run as machines, the optional cards as docks, and the wall between real names and anonymised copies, crossed after *tidy* and back before *site*. Its colours are the run's bar's. Parcels are interviews, by number only. A click on a station opens what its segment or card opens.
- 3.6.3 (2026-12-18): A setting of this computer, on the Settings page, chooses how the Workflow page shows where things stand: *Words and bars* or *Factory picture*. The picture itself came in 3.6.4.
- 3.6.2 (2026-12-18): On the Workflow page the cards for coding by an outside AI and for the package each have an icon of their own.
- 3.6.1 (2026-12-18): **Help is in a file you can edit, `app/ui/help.txt`**, laid out as `wording.txt` is. Edit it in Notepad, save, and reload Help (F5). Nothing in Help reads differently.
- 3.6.0 (2026-12-18): **The fixed words of the pages are in a file you can edit, `app/ui/wording.txt`**: the headings, sub-headings, words on buttons, short labels and pop-ups of the Projects, Workflow and Settings pages. Edit it in Notepad, save, and reload the page (F5); Qualcite is not started again. A name missing from the file shows on the page in square brackets. Sentences put together from counts stay in the program. Nothing on any page reads differently. See `docs/HOWTO-wording.md`.
- 3.5.6 (2026-12-18): **After a change to the names in the table, the *mishearings* part of the run no longer reads every transcript again.** What was found for names still in the table is kept, what was found for names gone is dropped, and the model is asked about the new names alone, and only about passages where something could be a mishearing of one. See `docs/HOWTO-mishearings-rerun.md`.
- 3.5.5 (2026-12-18): On the Workflow page a card's name and the smaller words after it stand on one line of writing.
- 3.5.4 (2026-12-18): On the Workflow page the four numbered steps are shaded light green, and the icons of the three optional cards are the same size. (The shading was taken away again in 5.0.0.)
- 3.5.3 (2026-12-18): On the Workflow page the two *Optional* banners are gone: each optional card carries its banner's words at the right of its heading. The last card is headed *Export project as single package*.
- 3.5.2 (2026-12-18): **On a site's Corpus page each interview's card shows the participant's real name beside the code**, read from the Participants sheet of the table when the pages are made. Nothing is added to the project folder. The pages in the site's folder have the names once the site is built again. See `docs/HOWTO-corpus-names.md`.
- 3.5.1 (2026-12-17): On the site and in a package, a passage reached by its link is centred in the window, where its whole turn used to be. Step 4 starts folded each time the Workflow page is opened.
- 3.5.0 (2026-12-17): **A size button on the site's player**: each click makes the video small, medium or large. The size is kept between pages. A site shows the button once it is built again.
- 3.4.1 (2026-12-17): A progress bar while a package is written: *pages*, *recordings*, *zip*.
- 3.4.0 (2026-12-17): **A package for a co-researcher** (then called a bundle): a read-only copy of the site with the recording of every interview, written as a dated folder and a zip by the last card on the Workflow page, or by `qualcite.py bundle`.
  - The co-researcher unzips it on their own Windows computer and opens it with `LAUNCH.cmd`. There is no program in it.
  - It is read only, and nothing that cannot work there is shown: no coding, no *Correct*, no editing of the codebook.
  - The ethics approval reference and who may hold the copy are required, and are on every page.
  - Never in it: the project folder, raw transcripts, the table, the local model, Gatehouse.
  - It holds real names and recordings. Give it only to people the ethics approval names. See `docs/HOWTO-bundle.md`.
- 3.3.8 (2026-12-17): The footer of Qualcite, Gatehouse and every built site reads *© Adam J. Taylor, Version n.n.n*, linked to the CC BY-NC-SA 4.0 licence.
- 3.3.7 (2026-12-17): On the Workflow page Gatehouse is a card of its own, under the card for coding by an outside AI.
- 3.3.6 (2026-12-17): On Gatehouse's page the heading above the kinds of prompt reads *New dialogue*.
- 3.3.5 (2026-12-17): On Gatehouse's page a kept dialogue opens under its own row of *Kept dialogues*, whose *Open* becomes *Close*.
- 3.3.4 (2026-12-17): On Gatehouse's page the box *The study, in a few sentences* is as tall as its text.
- 3.3.3 (2026-12-17): On Gatehouse's page *The outside AI* starts closed, and the page is as wide as Qualcite's.
- 3.3.2 (2026-12-17): **Gatehouse's settings and the API key are on Qualcite's Settings page** (card *Gatehouse: the outside AI*), and are kept in `O:\Qualcite-gatehouse`, so that a researcher's computers share one key. A key kept on one computer by an earlier version is moved there the first time Gatehouse runs. Qualcite itself still reaches no outside AI and never reads the key: each button runs Gatehouse once. Gatehouse's own page shows the settings read-only.
- 3.3.1 (2026-12-16): On a site's Themes page a cited passage named by its interview, or by its speaker in any capitals, links to its turn. Build the site again to see the links.
- 3.3.0 (2026-12-16): **Gatehouse is complete** (built in five steps, 3.2.2 to 3.2.8): a separate program, started from the Workflow page, in which the researcher discusses the project with an outside AI and writes prompts for it. It is given the anonymised AI export and its own folder, and nothing else. See `docs/HOWTO-gatehouse.md`.
- 3.2.8 (2026-12-16): Help's section on Gatehouse says what the provider states about training, how long what is sent is kept and how use is paid for, with the address of each statement, and gives each refusal the provider can make in plain words.
- 3.2.7 (2026-12-16): **A Themes page on every built site**, once an answer has been pasted back: each theme, memo and note has a page with its body, its cited passages linked to their turns by participant code and time, and the prompt it answers. *Archive* and *Restore* work when the site is opened with *Open the site*. Nothing in a theme is changed to real names. A site built before is shown as behind until it is built again.
- 3.2.6 (2026-12-16): **Answers from your AI.** On the Workflow page, paste an outside AI's answer to a kept prompt and click *Read the answer*. Themes, memos and notes are kept for the Themes page. Codebook changes are applied at once, all or none, after a dated copy of the codebook and its codings is kept; no change removes a coding. *Roll back the codebook* restores a copy and carries over later coding where it can. An answer that does not fit is refused with the reason, and nothing is changed.
- 3.2.5 (2026-12-16): **Gatehouse's dialogue and *Write the prompt*.** Four kinds of prompt: theme development, a question of the data, reorganising the codebook, improving the coding prompt. Every turn sends the study's description, the codebook and numbers about the interviews; interview text is sent only where you add it, with its words shown first, and never while step 3 has a row not checked or a suggestion not decided. The page shows what each answer cost. Every prompt ends with a fixed form in which the answer comes back to Qualcite.
- 3.2.4 (2026-12-16): The name is *Gatehouse*, with no article: *Start Gatehouse*, *Open Gatehouse*, *Stop Gatehouse*.
- 3.2.3 (2026-12-16): The prompt workshop of 3.2.2 is renamed Gatehouse and has its own icon. Its folders are renamed where they are; a key already typed is kept.
- 3.2.2 (2026-12-16): **The first part of Gatehouse (then called the prompt workshop): a separate program and its wall.** It is the one part of Qualcite that may reach an outside AI. It can read a project's AI export, write in its own folder, and reach the one `https://` address in its settings; it refuses everything else for as long as it runs. The API key is kept outside Qualcite's folder and every project folder, and is sent only to that address. Both programs run under the same Windows account: the separation is made by how Gatehouse is written, not by Windows.
- 3.2.1 (2026-12-16): Nothing in the program changed.
- 3.2.0 (2026-12-15): **On a site's Search page the time beside a turn in the context pane plays the recording from there**, in a player at the top of the pane. It is offered when the site is opened with *Open the site* and the interview's recording is on this computer.
- 3.1.1 (2026-12-15): The line at the top of a site's page, shown when the pages in the site's folder are behind the project, says first that your coding and corrections are saved. Its button is *Update the pages in the folder*.
- 3.1.0 (2026-12-14): **The Workflow page has four numbered steps: 1 Zoom files, 2 Draft the table, 3 Check the table, 4 The run.** Every step number on the pages and in Help moved up one.
  - **Add Zoom files from this computer.** A button in step 1 copies the files you choose into the inbox of the locked store. A file that is not a Zoom transcript, recording or chat file is refused, and nothing is ever replaced. Delete the originals afterwards: they are identifiable.
  - **Every part of the run has a second bar** while it is done, counting interviews, transcripts or the steps of the part.
- 3.0.1 (2026-12-14): The line of instructions under the run's bar is gone. Each segment says what a click on it gives when the pointer rests on it.
- 3.0.0 (2026-12-14): **Version 3.** Numbered after a real study ran end to end, from Zoom files to a built site: the table drafted and the wording tidied by a language model on the researcher's own computer, anonymised copies made only for an outside AI to code, and participants known by codes. The program is 2.9.41 with the number changed.

## Version 2

No version 2.0.0 was released. The numbers 2.9.0 to 2.9.41 are the steps in which version 3 was built and then tried on a real study.

- 2.9.41 (2026-12-14): **Everything the run makes is reached from the run's bar.** The report is the last segment, green and a button once a run has ended; it no longer opens by itself. The site is under the *site* segment and the NVivo files under the *qdpx* segment. The *Results* card of 2.9.37 is gone.
- 2.9.40 (2026-12-14): One button builds the site by itself: the one under the *site* segment of the run's bar.
- 2.9.39 (2026-12-14): The question asked when *Start the run* is pressed is Qualcite's own box and shows its whole message.
- 2.9.38 (2026-12-14): **The second look at the anonymised copies before an AI export is a choice, not a gate.** *Write the AI export* writes at once. A row the local model added that is not checked, or a suggestion not decided, still holds an export. Each export records, in numbers, whether the check had been taken.
- 2.9.37 (2026-12-14): **The run's bar is the control.** It stays on the page after a run; a click on a segment shows what that part did and a button that does that part by itself (`qualcite.py run --only PART`). The report, the site and the NVivo files are no longer numbered steps.
- 2.9.36 (2026-12-13): The run shows how far it has got in bars of segments: one for its eight parts and one for the interviews. See `docs/HOWTO-run-progress.md`.
- 2.9.35 (2026-12-13): `qualcite.py codes` is described in Help and in `docs/HOWTO-participant-codes.md`.
- 2.9.34 (2026-12-13): The *Zoom files* step says what its last number counts (interviews already in the project that have a recording), and how many transcripts are not in the project yet.
- 2.9.33 (2026-12-13): The help of `tools/word_to_vtt.py` (`--help`) lists its three commands.
- 2.9.32 (2026-12-13): `tools/word_to_vtt.py --all` converts every Word transcript in the store's `raw` folder in one go, where the speakers were renamed in Word.
- 2.9.31 (2026-12-13): `tools/word_to_vtt.py --audio` writes an audio file for each video that has no transcript, for transcribing in Word. It needs the program ffmpeg.
- 2.9.30 (2026-12-13): A new tool, `tools/recordings_check.py`, says which recordings go with no transcript and which transcripts have several recordings or none. It only reads.
- 2.9.29 (2026-12-13): **An interview with a Word transcript and no Zoom file can be brought in.** A new tool, `tools/word_to_vtt.py`, turns a Word transcript into a `.vtt` in Zoom's shape. Qualcite itself still reads `.vtt` only. See `docs/HOWTO-word-transcript.md`.
- 2.9.28 (2026-12-13): The AI export waits until every suggestion on the list has been accepted or rejected. The Workflow page opens as a list of steps with the next one open. The version number at the foot of the page is right again: 2.9.25 to 2.9.27 showed 2.9.24.
- 2.9.27 (2026-12-13): A build of the site is no longer stopped by a working folder an earlier build left behind, which OneDrive could hold open.
- 2.9.26 (2026-12-13): Help is rewritten in plain English and is under half its length.
- 2.9.25 (2026-12-13): The wording of the Workflow, Projects and Settings pages is gone through, and two messages that could be untrue when read are put right.
- 2.9.24 (2026-12-12): **Every sheet of the Anonymisation Table is kept in alphabetical order**, the Participants sheet by real name, each time Qualcite writes the table. The sorted table is kept only where it replaces exactly what it replaced before. Once, at the next run, every transcript is read again for mishearings. A model server that goes away part-way through an answer is started again.
- 2.9.23 (2026-12-12): A wording marked *replace* on the Participants sheet of the review workbook, as the scan offers for another form of a participant's name, is added to that participant's name forms and replaced by the participant's code.
- 2.9.22 (2026-12-12): **A fault in the build of the table put right.** A candidate whose Sheet cell named a sheet that cannot hold a replacement (Participants, Retained verbatim, Summary) made an empty row and was replaced by nothing. It is now skipped and counted. To put one right, give that row another sheet in the review workbook and build again.
- 2.9.21 (2026-12-12): A new tool, `tools/table_added.py`, says what a change added to the table, in numbers and yes or no, with no wording.
- 2.9.20 (2026-12-09): `qualcite.py carry` brings a study forward into a new project from an older locked store, with its table and its decisions; the recordings are moved. Backups of the table are thinned into `backups\archive`, never deleted (`qualcite.py backups`).
- 2.9.19 (2026-12-09): **An NVivo file with synchronised recordings**, written by a button or by `qualcite.py nvivo`. It holds real names and is written in the locked store, folder `nvivo`, and nowhere else. It goes one way: Qualcite never reads it back. To bring coding done in NVivo into Qualcite, use the anonymised `.qdpx` as before.
- 2.9.18 (2026-12-09): A turn corrected on the site stays corrected through every run. `P2` now sorts before `P10`.
- 2.9.17 (2026-12-08): The local model can take a second look at the anonymised copies before they go to an outside AI and list what could still identify someone, for a decision on the list (`qualcite.py look`). Nothing leaves the computer.
- 2.9.16 (2026-12-08): **The run.** *Start the run* takes a settled table to a built site by itself: mishearings, anonymising, tidying, anonymised copies, the project and its `.qdpx`, the site. It can be stopped and started again from where it stopped (`qualcite.py run`).
  - Qualcite starts and stops the model server itself; the places of its two files are given on the Settings page.
  - A mishearing found during the run goes into the table at once, marked as not reviewed, for you to check afterwards; an export for an outside AI waits on that check.
  - Every run has a report and is recorded in the locked store.
  - The only job left to an outside AI is coding: the outside second look and outside tidying are gone from the page.
- 2.9.15 (2026-12-08): Tidying works on pieces of about 40 words, and a year said in words stays in words.
- 2.9.14 (2026-12-08): **The order is turned round: the real wording is tidied first, and each interview's anonymised copy is made from it.** Every replacement is written down as it is made, in the locked store, so the site puts the real wording back from that list exactly, and shows the tidied wording with names in their normal form.
- 2.9.13 (2026-12-08): **The wording is tidied by the local model**, a piece of a turn at a time. An answer is kept only where it passes every check; otherwise that piece stays as it was. Answers are kept, so a stopped run goes on from where it stopped.
- 2.9.12 (2026-12-08): A fault in 2.9.11 put right: the change-over to codes could give one person several codes. Rows that share a pseudonym are now one participant. `qualcite.py codes-undo` puts the table back as it was before the change-over.
- 2.9.11 (2026-12-08): **A participant is known by a code, not a pseudonym**: the group's code and a number (`P3`, `SL2`), given by Qualcite when the table is built and never changed or given again. A table made with pseudonyms is changed over once with `qualcite.py codes`. Pseudonyms for a paper are yours to keep in a list of your own.
- 2.9.10 (2026-12-08): *Open the table check* writes the check afresh from the table as it is now.
- 2.9.9 (2026-12-08): The result of anonymising counts normal forms whose own row has a different substitution. It should be 0; the table check lists them.
- 2.9.8 (2026-12-08): Each interview has a normalised transcript in the locked store: the raw wording with every wording the table knows set to its normal form, so that a mishearing reads as the name that was meant. A wording with no capital where its row has one comes to the list for a decision.
- 2.9.7 (2026-12-08): A large project opens faster, and the Workflow page shows a line while the project is read.
- 2.9.6 (2026-12-08): *Accept* and *Reject* on the list of suggestions answer at once, and the last three decisions can be undone.
- 2.9.5 (2026-12-08): **One list of suggestions.** Drafting the table writes nothing into your table: a mishearing of a name the table holds is a suggestion like any other. Every suggestion is shown in the sentence it stands in.
- 2.9.4 (2026-12-08): *Reviewed* and *Remove* answer at once; the decision is written behind the scenes.
- 2.9.3 (2026-12-08): Rows the model put into the table are shown in their sentences. *Remove* asks no question, and the last three can be undone.
- 2.9.2 (2026-12-07): A general word (council, school, street) is not taken for a name. Mishearings that came out as an ordinary first name are looked for.
- 2.9.1 (2026-12-07): **The local model helps draft the table**, when its button is clicked or by `qualcite.py draft`. It reads the raw transcripts twice: for what could identify someone, and for mishearings of names already known. What it finds arrives as suggestions for you to accept, change or reject; Qualcite, not the model, writes each replacement. The table gains the columns *Normal form*, *Source*, *Reviewed* and *Only at*, and a sheet *Normal forms*. The suggestions show wording from the raw transcripts: never paste that list into an AI.
- 2.9.0 (2026-12-07): **Qualcite can speak to a language model running on this computer, and to nothing else.** The model server takes a key that Qualcite makes; Qualcite gives no real wording to a server that answers without it. The Settings page has a card for the model (`qualcite.py model`). Nothing in the workflow uses the model yet.

## Version 1

Versions 1.9.0 to 1.9.2 carried the design then called version 2, in which the site shows the interviews as they were spoken.

- 1.9.2 (2026-12-06): Building the site again soon after a build no longer fails while OneDrive is still uploading the last one: Qualcite waits up to twenty seconds.
- 1.9.1 (2026-12-04): **A turn can be corrected on its page, beside its recording.** Every turn has a *Correct* button when the site is opened with *Open the site*. What you type is shown at once and kept in the locked store. It reaches the project only through your table, with names replaced. Where it brings in a word the table does not know, the correction is held and the Workflow page lists the word for a decision: *Replace*, *Keep* or *Ignore the correction*. One button goes back to the wording before any correction.
- 1.9.0 (2026-12-04): **The site shows the interviews as they were spoken, with real names**, put back on the researcher's computer with no AI.
  - The site is written in the locked store, folder `web`, and nowhere else. Without the locked store there is no site.
  - The project folder is unchanged: anonymised text only, and that is all an AI is given.
  - Coding by hand is done in the real wording and kept in the project as positions in the anonymised text.
  - *Sources* is now *Corpus*, the recording plays in a floating panel, and every page carries a line saying that it holds real names.
  - **Never paste from the site into an AI, or show an AI a picture of it.**
- 1.1.0 (2026-12-03): **An inbox for new Zoom downloads.** The locked store has three new folders, `inbox`, `audio` and `chat`. Drop downloads into `inbox` as Zoom gives them and click *Sort the inbox*: transcripts, video, audio and chat files are each moved to their folder. Nothing is copied and nothing is replaced.
- 1.0.0 (2026-12-02): **One Workflow page, and the site apart from Qualcite.**
  - A project has one working page, *Workflow*, with each action in one place and a *Now* line that says what most needs doing. The Prepare, Hand-over, AI coding, Sources, Codebook, Search, Site and Export pages are gone.
  - The site is written to a folder of its own and has its own program: double-click `Open-site.cmd` in the site's folder, or click *Open the site*. Qualcite does not have to be running.
  - Reading, playing recordings and coding by hand are done on the site, not in Qualcite.

## Version 0

These versions came before the Workflow page. Most of the pages and routes they describe were replaced in 1.0.0 and in version 3.

- 0.18.0 (2026-12-01): Suggestions for phrases the table already holds with a different replacement are marked, left out of *Accept all*, and can be rejected together.
- 0.17.2 (2026-12-01): A participant's pseudonym is no longer taken for a real name when a row is added to the table.
- 0.17.1 (2026-12-01): When the table refuses a row, the reason is shown at the foot of the window, where it can be seen.
- 0.17.0 (2026-12-01): A person the AI could not tell apart is accepted under the marker `[a name]`, which any number of rows may share. People who become `[a name]` cannot be told apart in the anonymised text.
- 0.16.2 (2026-12-01): The page counts, by reason, the rows that *Accept all* will leave on the list.
- 0.16.1 (2026-12-01): *Accept all* takes every row left on the list that can go into the table, and asks one question only.
- 0.16.0 (2026-12-01): The second look by an outside AI keeps people apart: each person gets a numbered marker of their own, a general placeholder such as `[name]` is refused, and an accepted phrase goes into the table in the transcript's own wording.
- 0.15.4 (2026-11-30): *Accept all* for the list of suggestions, each recorded as accepted with the rest.
- 0.15.3 (2026-12-01): The step that hands transcripts to an AI for a second look writes its own instructions, and shows the sentence to give the AI only once they exist.
- 0.15.2 (2026-11-29): A second layout of raw transcript is read: the speaker on a line of its own under the timing.
- 0.15.1 (2026-11-29): Interviews with a blank group and interviews not matched to a participant are counted apart, each with what to do. A speaker label that holds a participant's name with something added now identifies the participant.
- 0.15.0 (2026-11-28): A footer with the version on every page of Qualcite and of a built site. *Fold all* and *Unfold all* on every page that has sections.
- 0.14.0 (2026-11-28): The name an AI's codings are recorded under is a setting. Every suggestion accepted or rejected is recorded in the locked store (`audit/second_look.csv`).
- 0.13.1 (2026-11-28): Where a computer does not know a project's locked store, the note that says so links to Settings.
- 0.13.0 (2026-11-28): **Handing over to an AI.** A page shows what in the project is waiting for an AI, in counts and anonymised names. Two routes: an AI given the project folder, with written instructions, and an AI used by copy and paste, one interview at a time. Qualcite sends nothing anywhere.
- 0.12.0 (2026-11-28): **The site with recordings.** *Build the site* writes read-only pages of the project: an overview, a page for each interview and each code, Search, Groups, Ethics and About. Each interview plays against its recording: click a timestamp to play from there. Local only: no shareable edition.
- 0.11.1 (2026-11-28): A `.qdpx` exported from NVivo 15 is read back. Times in Qualcite's `.qdpx` are written in UTC, as NVivo reads them.
- 0.11.0 (2026-11-28): **One `.qdpx` file, kept current.** Qualcite rewrites the project's `.qdpx` after any change and checks it against the REFI-QDA schema. Each participant group is a Set. Codes and codings can be brought back from a `.qdpx` worked on elsewhere, onto interviews already in the project whose text is the same; nothing is removed.
- 0.10.0 (2026-11-28): **Qualcite shows anonymised text only**, and transcripts come in one way: as raw Zoom files. The identifiable view and the Import page are gone. A project from 0.6.2 or earlier is recognised, refused and left untouched.
- 0.9.0 (2026-11-28): **A project has two places:** the project folder, which holds anonymised material only, and a locked store on OneDrive for raw transcripts, recordings and the Anonymisation Table. Qualcite refuses any arrangement in which one is inside the other. Participant groups are defined for each project and are optional.
- 0.8.0 (2026-11-28): Qualcite has one copy of its own anonymising scripts. The build of the table fills in each participant's interview date from the transcript's file name.
- 0.7.0 (2026-11-28): Qualcite starts at `http://localhost:8791`, and starting it twice opens the copy already running. An invented study is used for all testing.
- 0.6.2 (before 2026-11-28): On the Prepare page each step folds away and can be skipped.
- 0.6.1 (before 2026-11-28): The program folder is tidied; `Qualcite.cmd` stays at the top.
- 0.6.0 (before 2026-11-28): A Prepare page: the whole route from Zoom `.vtt` files to a project runs inside Qualcite.
- 0.5.1 (before 2026-11-28): An icon and a Desktop shortcut.
- 0.5.0 (before 2026-11-28): A Help page, and an info button on every element of the Import and export page.
- 0.4.0 (before 2026-11-28): Search rebuilt: AND, OR, NOT, phrases, prefixes, words near each other, a context pane, CSV export.
- 0.3.0 (before 2026-11-28): Works with transcripts anonymised first; importing a transcript again carries its coding across.
- 0.2.0 (before 2026-11-28): A folder and file picker: every path box has a *Browse* button.
- 0.1.0 (before 2026-11-28): The first version.
