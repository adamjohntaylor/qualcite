# Updating Qualcite from its Projects page

This note is for anyone who uses Qualcite on a Windows computer and wants to move to a newer version without setting the computer up again. It applies from version 6.5.0. A copy of version 6.4.3 or earlier does not have the link described here: see *An older copy*, below.

## In short

1. Start Qualcite. It opens on the **Projects** page; from a project, click *Qualcite* at the top left to come back to it. The first thing under the heading, above the list of projects, is the link **Check latest version**. (In versions 6.5.0 to 6.5.3 the link is the first thing on the Settings page of a project.)
2. Press it. Qualcite asks GitHub, the website where Qualcite is published, which version is the latest.
3. If a newer version is published, the link changes to **Update available**. Press it again. Qualcite downloads the new version, closes, puts it in place, and opens again by itself.

Nothing is asked of GitHub until you press the link. Qualcite never looks for a newer version by itself: not when it starts, not on a timer, and it shows no reminder.

## What you see

| The link says | Beside or under it | What it means |
|---|---|---|
| **Check latest version** | *Version 6.5.0 is in use.* | Nothing has been asked yet |
| **Checking** (cannot be pressed) | | GitHub is being asked. This takes a few seconds at most |
| **Check latest version** | *You have the latest version, 6.5.0.* | No newer version is published |
| **Update available** | Both version numbers, a link *What has changed*, and a sentence saying that pressing again installs it and that Qualcite will close and open again | A newer version is published. Nothing has been changed yet |
| **Updating** (cannot be pressed) | What Qualcite is doing at that moment | The second press. Leave the computer to it |
| **Check latest version** | *Qualcite could not check for a newer version. Nothing has been changed.* and the reason | GitHub could not be reached, or did not give an answer that could be used. Try again later |

There is no box asking *Are you sure?* The sentence beside **Update available** does that job: read it before you press.

*What has changed* opens the page of that version on GitHub in your browser. The same list comes with each version as `docs/CHANGELOG.md`.

## What a check sends, and where

A check contacts GitHub. That is the one thing the link does that reaches the internet, and it is the reason the link exists as something you press.

- **What is sent:** the question, and nothing else. No name, no key, no version number, and nothing about any project, transcript, table or setting.
- **What GitHub sees:** this computer's internet address, as any website you visit does, and that the question came from Qualcite's updater.
- **Where it goes:** `api.github.com`, and for a download `release-assets.githubusercontent.com`, to which GitHub passes the download on. The updater refuses to be sent anywhere else.
- **No research data is sent.** The part of Qualcite that does this is a small program of its own (the folder `updater`). It is never told where a project or a locked store is, and it opens nothing in Qualcite's `config` folder. The main program still connects to nothing but the language model on this computer.

## What an update does

After the second press:

1. **Asks again** which version is the latest. The page cannot tell Qualcite which version to fetch, or from where.
2. **Downloads** that version's zip to a temporary folder.
3. **Checks the download.** GitHub publishes a fingerprint (a SHA-256) for the file. If GitHub gives none, or the download does not match it, the update stops and nothing is changed.
4. **Unpacks it** into a dated folder inside Qualcite's own folder, `updates\<date and time>_<old version>-to-<new version>`, and checks that what is inside is the version offered. A zip that holds a file for anywhere outside that folder, or for `config`, is refused whole.
5. **Closes Qualcite** and waits until it has ended.
6. **Keeps the old version.** A copy of every program file that is about to be replaced is put in `old`, in that dated folder.
7. **Puts the new files in place**, in the same Qualcite folder, so the shortcut on the Desktop goes on working.
8. **Starts Qualcite again**, in a window of its own. The Projects page shows the new number.

Steps 1 to 4 happen while Qualcite is still open and change nothing of the program. If any of them fails, the page says why and Qualcite carries on as it was.

## What is never touched

- Your **project folders** and their **locked stores**.
- **`config`** in the Qualcite folder: the list of your projects, where each locked store is, and the local model's settings and key. Because the update is made in the same folder, Qualcite still knows your projects afterwards. Nothing needs to be opened or confirmed again.
- **Gatehouse's settings** and API key.
- **`%LOCALAPPDATA%\Qualcite`**: the model, its server and ffmpeg.
- **Anything in the Qualcite folder that did not come with a release.** Only files that a release supplies are replaced. A file of your own is left where it is.

A file that the old version had and the new version no longer has is moved into the dated folder. It is not left behind and not deleted.

## When Qualcite will not update

An update is not made while anything else is under way. The page names what to finish or close, and nothing is changed.

| The page says | What to do |
|---|---|
| *The table is being drafted*, *The project is being built*, *The anonymised copies are being checked*, *A package is being written* | Wait until it has finished, or stop it, then check again |
| *Qualcite is in the middle of something* | A site is being built, the model is being tested, or files are being added. Wait, then check again |
| *The .qdpx file is being brought up to date* | Try again in a moment |
| *Gatehouse is open* | Click *Stop Gatehouse* on the Workflow page |
| *A site Qualcite built is open* | Close the site's window |
| *Another Qualcite is running on this computer* | Close it |
| *Version ... needs a newer Python than this computer has* | Download the release from GitHub and run its `Setup.cmd` (`docs/HOWTO-setup.md`) |

## If the new version needs something this computer lacks

The updater installs nothing but Qualcite's own files. If the new version needs something more (another Python package, a newer model), the update is still made, and a box then says what is lacking and asks you to run **`Setup.cmd`** in the Qualcite folder. Setup is safe to run again and installs only what is missing. The Projects page says the same until the next update.

## If you had changed the words

`app\ui\wording.txt` and `app\ui\help.txt` are yours to edit (`docs/HOWTO-wording.md`). A new version brings its own copies, and they go in. If you had changed either file:

- your file is kept, exactly as you left it, in `old\app\ui` in the dated folder;
- a box tells you so when Qualcite opens again, with the folder's full path, and the Projects page repeats it.

Copy your changes from the kept file into the new one. Do not copy the whole old file over the new one: an entry that the new version added would be missing, and would show on the page as its name in square brackets.

## If something goes wrong

**The update fails part of the way.** The old files are put back from the dated folder, the old version is started, and a box says that the update did not go through. Nothing of yours was changed. You can try again from the Projects page.

**The new version does not start.** If the new version has not started within a minute and a half, the same happens: the old files are put back and the old version is started.

**The computer is turned off, or loses power, in the middle.** No file is ever half-written: each is the old one or the new one, whole. Start Qualcite as usual. Before it starts, `Qualcite.cmd` finds the note the updater left (`updates\unfinished.txt`), puts the old version back, and tells you. Then press the link again.

**Qualcite does not open at all afterwards.** Open the newest dated folder in `updates`. Copy everything inside its `old` folder over the Qualcite folder, replacing what is there. That is the version you had.

**You want the old version back for another reason.** The same: the `old` folder of each update holds the program files of the version before it.

## The `updates` folder

Each update leaves one dated folder in `updates`, holding the old program files (a few megabytes) and a short record of what was done. Qualcite reads only `updates\last.json`, to say on the Projects page how the last update went. Once you are content with a new version you may delete the dated folders. Do not delete anything while `updates\unfinished.txt` is there.

## A copy kept with git

If the Qualcite folder is a clone of the repository (it has a `.git` folder), the update is made by git and never from the zip.

- It moves the clone **to the commit of the published release**, fast-forward only. It does not go to the tip of `main`, which may hold work that is not yet released. `Qualcite-UPDATE.cmd` is still the way to take the tip.
- If there are **changes not committed**, or **commits not pushed**, nothing is changed and the page says to run `Qualcite-PUSH.cmd` first.
- The clone's origin must be Qualcite's repository on GitHub, and the clone must be on `main`.
- A clone that is already at or past the latest release has the latest version.

## An older copy

A copy of version 6.4.3 or earlier has no link. Bring it to the newest version once, by hand, as `docs/HOWTO-setup.md` describes under *A newer release*. From then on the link does it.

## For whoever looks after the computer or the network

| | |
|---|---|
| Addresses | `https://api.github.com` and `https://release-assets.githubusercontent.com`, port 443. For a copy kept with git, git also uses `https://github.com` |
| When | Only when the link is pressed |
| Certificates | Checked against the computer's own list. A connection that cannot be made safely is not made |
| Proxy | The proxy set in Windows (*Settings*, *Network & internet*, *Proxy*, a server's address) or in the environment (`HTTPS_PROXY`) is used. **An automatic configuration script (a PAC file) is not read.** On a network that offers only a script, the link says that GitHub could not be reached; update by hand as for an older copy |
| How often | GitHub answers sixty such questions an hour from one internet address. Past that, the link says that GitHub is limiting how often this address may ask |
| What is written | Qualcite's own program files, `release.json` beside them (the list of a release's files), and the `updates` folder |

## Where to read more

- Help inside Qualcite, *Checking for a newer version*.
- `docs/HOWTO-setup.md`: setting a computer up, and a newer release by hand.
- `docs/HOWTO-wording.md`: changing the words on the pages.
- `docs/DESIGN.md`, section 22: how the updater is built, and what keeps it apart from the main program.
