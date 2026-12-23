# LED Matrix

Desktop app for the two **Framework Laptop 16 LED Matrix** input modules — the 9×34 greyscale wells beside the keyboard.

Pick a looping animation for each side, play Flappy Bird / Snake / Pong, paint Game of Life, **drag with the mouse to sketch**, or park a **utility** on a well (Timer, Clock, Pomodoro, that kind of desk tool). One Python package on **Linux, macOS, and Windows**. Clone it, run it, and you get a local control window.

Not an official Framework Computer product. MIT licensed.

## What you need

- **Python 3.11+** on Linux, macOS, or Windows
- A **Framework Laptop 16** and at least one LED Matrix input module for real LEDs
- `--simulate` works on any computer with no USB hardware
- No required pip packages. Linux/macOS serial uses the standard library (`termios`). Windows uses the Win32 serial API (also stdlib). Optional: `pip install pyserial` if discovery misses a COM/`cu.usbmodem` port
- Optional: `ffmpeg` on your PATH to play `.mp4` / `.webm` / `.mov` clips. Animated GIFs work without it
- Chrome, Chromium, or Edge is preferred for the app window. If none are installed, the server still starts and prints `http://127.0.0.1:43173`

## Personal Notes
This is my first app, so I hope you like it ;)
Just got my first laptop that I own, and I'm so happy that it's the Framework 16!!
I was encouraged by my wonderful uncle Stephon Lawrence to use Omarchy as my frist Linux OS.
100% don't regret listening to him!

Omarchy is a beautiful OS that is filled to the brim with features that my Mac and Windows brian could only dream of.
And when paired with the Framework 16 its a AI work-horse!!

I am also going to admit that this App was vibe-coded along-side Cursor and Opencode.

Though Cursor did most of the heavy lifting, and Opencode did a lot of the terminal management, I am still proud of how close I programmed, edited, and promted the idea I had.

There is a time and place for AI, and I can confidently say, that this is where it belongs.(At least for me)

So you can definitely count on me using these tools to speed up my usual process in more of my projects in the future!

## Install

Copy the project from GitHub, then run it **from inside that clone**. Keep the folder where you put it (do not rewrite files by hand in a second copy).

```bash
git clone https://github.com/Neotech3000/led-matrix.git
cd led-matrix
```

### Linux (Omarchy, Arch, Fedora, Debian, Ubuntu)

`./install.sh` is Linux-only. It needs **Python 3.11+** and will ask for your password **once** if the udev rule is not already on the machine.

```bash
chmod +x install.sh uninstall.sh run
./install.sh
led-matrix
```

What success looks like: an **LED Matrix** item in the app menu, and both wells light when you open it.

The script:

1. Writes `~/.local/bin/led-matrix`. That launcher `cd`s into **this clone** and runs `python3 -m matrix_deck --gui --host 127.0.0.1 --port 43173`.
2. Adds an **LED Matrix** menu entry (press **Super**, the logo key, then type **LED Matrix**).
3. Installs a udev rule with `sudo` **only if** `/etc/udev/rules.d/50-framework-led-matrix.rules` is missing, so the modules work without root. Windows and macOS do **not** use udev.
4. May append `~/.local/bin` to your `PATH` in `~/.bashrc` or `~/.zshrc` if that line is not already there.

No pip. No `pyserial`.

### macOS

Python 3.11+ from python.org or Homebrew (`brew install python`). No udev rule.

```bash
python3 -m matrix_deck --gui --host 127.0.0.1 --port 43173
python3 -m matrix_deck --simulate
python3 -m matrix_deck --list
```

Discovery looks at `/dev/cu.usbmodem*` and, when `ioreg` is available, keeps devices with USB VID `32AC` PID `0020`.

### Windows

Python 3.11+ from python.org (the installer can add the `py` launcher). No udev rule and no custom kernel driver.

Windows should attach the built-in **USB CDC (usbser)** COM port when you plug in a Framework LED matrix. In Device Manager that looks like a **USB Serial Device** (`VID_32AC&PID_0020`). If it shows as an unknown device, assign the Microsoft usbser / USB Serial Device driver — do not install a third-party kernel driver.

```bat
py -m matrix_deck --gui --host 127.0.0.1 --port 43173
py -m matrix_deck --simulate
py -m matrix_deck --list
```

Or double-click / run `scripts\led-matrix.cmd` (PowerShell: `scripts\led-matrix.ps1`). `python -m matrix_deck` works too if `python` is on your PATH.

### Update from GitHub

Stay in the **same clone**. `git pull` is enough; do not install a second copy or rewrite features by hand.

1. `cd` into that `led-matrix` folder.
2. `git pull` — fetches the latest code into this folder.
3. **Quit the background engine**, not just the control window. Closing the window now leaves the Python daemon running on port **43173**, so a pull would keep serving the old UI. Use **Quit** in the window, or:
   - Linux / macOS: `python3 -m matrix_deck --stop`
   - Windows: `py -m matrix_deck --stop`
4. Open it again (`led-matrix`, `python3 -m matrix_deck --gui`, or `py -m matrix_deck --gui`). That reuses a live daemon when the version matches, or starts a new one.

On Linux you do not need to re-run `./install.sh` after a pull unless you deleted the launcher.

### Uninstall (Linux menu entry)

From inside the clone:

```bash
./uninstall.sh
```

That removes the `led-matrix` launcher, the app-menu entry, and the icon. It does **not** delete your git clone and does **not** remove the udev rule.

### First-time notes

- `git clone` copies the project. `cd` moves into that folder.
- Linux: if the app is “command not found”, open a new terminal so `~/.local/bin` is on your `PATH`, or log out and back in.
- Linux: if both wells stay dark and the pills say `permission denied`, unplug the two LED modules and reseat them after the udev rule is installed.
- Windows: if `--list` is empty with the modules plugged in, check Device Manager for a usbser COM port, then try `py -m matrix_deck --left COM3 --right COM4` with the ports you see.

## Using the app

- Click a well to send keyboard input there.
- The catalog is **split** across the two rails — first half on the left, second half on the right — so each column is shorter to scroll. A card plays on its rail's well. Drag it onto either well, or use the **L** / **R** badges, to send it to the other side.
- **L** / **R** badges on a card send that animation to either well.
- Brightness and **speed** sit in the top bar. Speed scales every animation (0.25×–2.5×).
- **Search** and the type chips sit **under the two live wells**, not in the top bar. Type a few letters — spelling can be sloppy. Tab fills in the best match; Enter runs it on the well you last clicked.
- Type filters sit **under the two live wells**, grouped as Play, Tools, Mood, System, and Media instead of one wrapping pill row. **All** **Favorites** **Game** **Loop** **Draw** **Utility** **Weather** **Music** **Puzzle** **Status** **Ambient** **Omarchy** **Windows** **Linux** **Arch** **Mac** **Video** still filter the library; fuzzy search still applies on top of the selected type. **Favorites** is a filter, not a catalog kind.
- **Left / Linked / Right** under the wells chooses where the next card plays. **Linked** sends the same animation to both modules. **L** / **R** badges and drag-and-drop still pick a single side.
- **Hearts** on each card save a global favorite. The **Favorites** chip shows only those.
- **Groups:** click **New group**, name it (for example Desk mix), and it appears in the bubble row immediately — no restart. Each bubble has two targets: the **name** opens/filters that group (members only; an empty group still shows the full catalog). The **+** enters selection mode without opening it — the catalog stays on All/type/search so you can tap many cards (or card + / heart) to add. Banner: “Adding to Desk mix — tap cards to add. Esc or Done to exit.” Click **+** again, **Done**, or Escape to leave; click the name while adding to review the group. Each bubble has its own **Random** that cycles only that group (10–30s, both wells, skip sketch/sand). Top-bar **Random** still walks the whole catalog. Group random and catalog Random are mutually exclusive; assigning a card by hand turns that shuffle off.
- Favorites, groups, scenes, and settings (idle dim) are saved in the app data folder:
  - Linux: `~/.local/share/led-matrix/library.json`
  - macOS: `~/Library/Application Support/led-matrix/library.json`
  - Windows: `%APPDATA%\led-matrix\library.json`
- **Video / GIF:** open the **Video** chip. Six built-in samples are already there — tall loops (Waterfall, Rocket, Equalizer, Runner) for one well, and wide loops (Silhouette, Orbit) that rotate 90° across both wells. Click **Video / GIF** or **Video / GIF together** and a sample starts immediately. Drop your own `.gif` (or `.mp4` / `.webm` / `.mov` if `ffmpeg` is installed) onto the player panel. Hiding a sample does not delete it; **Restore samples** brings it back. Your clips and downscaled frames live next to `library.json` in a `clips` folder. GIFs work with stock Python; video files need `ffmpeg` on your PATH.
- **Random** shuffles both wells through the catalog. Each loop stays up for 10–30 seconds. Click a card to stop. Sketch, falling sand, and every other draw mode stay out of the shuffle; utilities can appear (Timer starts at 60 seconds).
- The live preview stays in the **middle**; the catalog is split left/right of it.
- **Reload** closes stale USB ports, rescans the LED modules, and reconnects.
- **Quit** shuts the background engine down. If the control window stays open, it shows that the engine stopped — close it and relaunch Matrix Deck to start again.
- **Omarchy themes:** on Omarchy/Arch the control chrome (buttons, type chips, group bubbles, hearts, sliders, selection, focus rings) follows the active theme in `~/.config/omarchy/current/theme` or `~/.local/state/omarchy/current/theme`. Colors come from `colors.toml`, or from Alacritty / Kitty / Waybar when that file is missing. Switching themes updates the window live — no restart. **The app background stays the graphite chassis**; theme wallpaper and light theme backgrounds are not painted onto the page. Without Omarchy (Windows, macOS, a plain VM) the UI uses the instrument palette: graphite surfaces, hairline borders, and a restrained copper accent.

### What's new in 2.11.0

- Control window restyled as a hardware instrument: recessed 9×34 wells, grouped library filters, Left / Linked / Right play targets, and quieter chrome. All previous controls stay, including Reload, Video / GIF, and Omarchy theme following.
- Windows, Mac, Linux, and Arch wells redrawn at 9×34: a four-pane Windows emblem, a true bitten Apple, pixel-art Tux with a real blink, and a symmetric Arch chevron.

### What's new in 2.10.0

- New **Video** type: play a GIF or video on one well (**Separate**) or span both wells as one 18×34 canvas (**Together**). Six original sample GIFs are built in, so the Video chip plays something immediately. Upload your own clips from the player panel. GIFs decode in-process; MP4/WebM/MOV need optional `ffmpeg`.

### What's new in 2.9.2

- The **LEDs On / LEDs Off** switch is gone. **Reload**, **Swap L/R**, and **Quit** stay in the top bar. **Quit** still asks Yes / No, and if the window stays open it shows the engine-stopped screen.

### What's new in 2.9.1

- **Quit** is the intentional way to shut the background engine down. After Quit the control window closes when the browser allows it; otherwise it shows **Engine stopped — close this window and relaunch Matrix Deck to start again** and disables stale controls.
- **Reload** reconnects after a module is unplugged and plugged back in.
- Toasts stack in a column with a gap, dedupe repeats, and keep at most three visible so error messages never overlap.

### What's new in 2.9.0

- Closing the control window no longer turns the LED wells off. A background engine keeps driving the matrices on Windows, macOS, and Linux. Reopening the app attaches to that engine instead of failing on port 43173.
- **Stop** in the window, or `--stop` on the command line, shuts the engine down and turns the wells off. `--status` reports whether it is running.
- **Reload** now closes stale USB/serial ports, rescans the Framework LED Matrix modules, and reconnects. It no longer just refreshes the browser chrome.
- The control panel is tighter and clearer: connection errors show on the well pills, Reload reports the real reconnect result, and GPU-heavy effects from before stay off (sprite-cached preview, 1.5× HiDPI cap, hidden-window pause).

### What's new in 2.8.5

- The live well preview no longer rebuilds a radial glow for every LED on every frame. LED sprites are cached, unchanged frames are skipped, and the preview pauses while the window is hidden or minimized. Hardware wells keep running either way.
- The Chromium app window starts with a leaner process set so the control UI pulls less GPU and VRAM while it sits open.

### What's new in 2.8.4

- **Reload** closes stale USB ports, rescans the LED modules, and reconnects — use it if a well goes blank, the app looks stuck, or you unplugged and moved the matrices.
- **Swap L/R** flips which physical module is Left and which is Right if detection got it backwards. It sticks in `library.json` so the next launch keeps it. `--swap` on the command line does the same.

### What's new in 2.8.3

- **Sound bar** is a live equalizer: nine meters follow the laptop's actual sound, not a fake bounce. Linux taps the Pulse/PipeWire playback monitor, Windows uses WASAPI loopback, macOS uses the default input (mic, or a loopback device if that is the default). If nothing can be opened it moves like **Equalizer** until a tap is found. Utility chip.

### What's new in 2.8.2

- **Windows**, **Linux**, **Arch**, and **Mac** are their own type chips, not under Omarchy. Omarchy stays the 28 screensaver wells.

### What's new in 2.8.1

- **OMARCHY** on the well is sideways, first letter at the **bottom**, reading toward the top.
- The Omarchy chip is **28 screensaver** wells (branded word/mark, the tte-style savers, plus mixed-in **Pendulum / Helix / Scanner / Fountain** loops). **Windows**, **Linux** (Tux), **Arch**, and **Mac** marks sit beside them. Catalog is **904**.

### What's new in 2.8.0

- **Omarchy** is a new type chip: loops inspired by Omarchy itself and by the idle screensaver (`tte` / `ttfx` on `screensaver.txt`). **Omarchy Screensaver** cycles those effects the way the desktop saver does. Greyscale, no strobes. They run on Linux, Windows, and macOS; you do not need Omarchy installed.

### What's new in 2.7.2

- **Maze** is a game now, not a loop. Arrows, WASD, or a tap steer you to the exit. Reaching it scores a point and **carves a new maze** — every start and every win is a different layout. Autopilot walks a path until you take over.

### What's new in 2.7.1

- Arrow keys always go to the focused well's game (Tetris, Snake, Pong, …). Card hopping with ↑/↓ is gone. The search box no longer shows a `(/)` hint, and `/` is not a shortcut.
- The catalog is split across the two rails again (first half left, second half right) so each side is shorter to scroll.
- The per-well **↔** flip option is removed.

### What's new in 2.7.0

- **Scenes.** **Save scene** stores both wells plus brightness and speed under a name; the chip recalls it in one click, **↻** overwrites it with what is playing now, **×** asks Yes / No inline. A scene can carry a daily time window (for example 22:00–07:00, wrap-around is fine) and the app applies it itself on the wall clock, once per window, even with the browser closed. `/api/scenes` (GET/POST), `/api/scenes/delete`, `/api/scenes/apply`.
- **Idle dim.** Turn on **Idle dim** in the top bar and pick the minutes. After that long with no input (clicks, keys, strokes, sliders, scene changes — frame polling does not count) both wells fade to about 8 % over one second; any input ramps them back over one second. No steps, no flashes. The brightness label shows `180 → 14` while dimmed. Persisted in `library.json` under `settings`.

### What's new in 2.6.0

- **Drag a card onto a well.** Real HTML5 drag-and-drop: the bezel lights up with “Drop to play on Right” while you hover. The **L**/**R** badges and plain clicks still work for touch and keyboards.
- **Live thumbnails.** The two playing cards show a tiny live 9×34 copy of the well. Hover (or focus) any other card to see a few cached frames from `/api/preview?id=…`; previews are rendered once on the server and cached.
- **The library is virtualized.** Only the cards in view (plus a small overscan) exist in the DOM, so favorites / assign / focus changes patch individual cards instead of rebuilding the list.
- **Groups reorder and rename.** Drag a bubble to reorder (or Alt+← / Alt+→ on its name), click ✎ or double-click the name to rename inline. Both persist through the library file.

### What's new in 2.5.0

- The card that is playing gets an accent left border and a **Playing · Left / Right** caption; the well that receives keyboard input glows and shows **Keys → Left** (or Right) in its header. Press **1** / **2** to move keys between wells.
- Press **?** (or the `?` button in the top bar) for a themed keyboard-shortcuts sheet: global keys, what each well is playing and how to drive it, plus every game and utility hint. **Esc** closes it. **F** favorites whatever the focused well is playing.
- Brightness and Speed show their value (`180`, `1.0×`); double-click a slider to reset it.
- Short toasts at the bottom confirm actions (“Clock → Left”, “Added to Desk mix”) and surface save errors instead of swallowing them. Going offline shows “Offline — retrying”.
- Deleting a group asks **Yes / No** inside the bubble instead of a browser dialog.
- The long instructions paragraph is now a one-time hint with a **Got it** button; the `?` sheet keeps the same text.
- Narrow windows (< 980px) put the two wells first and merge the library into one list; cards go to the focused well and the **L**/**R** badges still pick a side.
- Keyboard and screen-reader friendly: visible focus rings on cards, chips, hearts, and groups; cards respond to Enter / Space; well names and HUDs announce politely; `prefers-reduced-motion` turns off hover transitions.
- `/api/frame` no longer carries the 872-item catalog on every 50 ms poll — only a `catalogRev`. The UI loads `/api/animations` once and refetches when the revision changes, so each frame is a few KB instead of ~100 KB.

### Games, Sketch, Marquee, Utilities

| Module | How to play |
| --- | --- |
| **Flappy Bird** | Click the well, press Space / W / ↑ to flap. Autopilot until you take over. Default: left. |
| **Fish tank** | Ambient loop. Default: right. |
| **Snake** | Tap a **side of the well** (left/right/up/down), or WASD / arrows. Auto-plays until you steer. |
| **Pong** | You are the bright **bottom** paddle. Drag anywhere on the well or use ← →. |
| **Game of Life** | Drag to paint live cells, Shift-drag to erase. R reseeds, P pauses. |
| **Sketch** | **Drag on the well — one LED per pixel.** Shift-drag erases. C clears. |
| **Falling sand** | Drag to pour sand. Shift-drag erases. C clears. |
| **Breakout / Dodge** | Drag or ← →. |
| **Tetris** | WASD or arrows. Live score at the top of the well. |
| **Maze** | Arrows, WASD, or tap toward the exit. A new maze each round. |
| **Invaders** | ← → to move, Space to shoot. |
| **Dino run / Flappy** | Click or Space. |
| **Frogger / Racetrack / Catcher** | Hop or steer with tap / ← →. |
| **Asteroids / Space shooter / Centipede / Cannons** | Arrows + space, or tap to fire. |
| **Brick stack / Jumper / Pinball table** | Space or click to drop / hop / kick. |
| **Slither / Whack** | Steer a wrapping worm, or tap moles. |
| **Sokoban / 2048 / Connect 4** | Arrows (swipe 2048). Connect 4 drops vs a simple AI. |
| **Minesweeper / Memory / Lights out / Simon / Rhythm** | Click the well. Shift-click flags mines. |
| **Marquee** | Type in the field under the well. Default text is FRAMEWORK. Letters enter at the top and loop down. |
| **Clock** | Local time, stacked hours / minutes / seconds. Utility. |
| **Timer** | Countdown from 60 seconds (wall clock, so Speed does not cheat). Click/space start-pause, ↑↓ or +− add 30s, C/R reset. |
| **ECG** | A scrolling EKG trace (no heart icon). |
| **Hearts** | Lots of falling hearts. |

**Utilities** (the Utility chip): Clock, Timer, Pomodoro (25/5), Stopwatch, UTC, Date, Week number, Fuzzy clock (FIVE PAST), Binary clock, Seconds bar, Alarm (flash at :00), Tap tempo, Battery, CPU pulse, **Sound bar** (live EQ from the laptop), Moon phase, Dice, Coin flip, Progress, Chess clock, Breath pacer (box 4-4-4-4), Water reminder, Focus bar, plus about eighty more timers, dice, calendars, reminders, and converters.

Each type is limited to **about 100** unique animations: **loop**, **game**, **sketch** (Draw), **utility**, **weather**, **music**, **puzzle**, **status**, and **ambient**. **Omarchy** is a smaller screensaver pack. **Windows**, **Linux**, **Arch**, and **Mac** are OS marks. **Video** is the GIF / clip player. Favorites is only a filter.

There are **907** animations. Click a well, then use the keyboard for games and timers. The catalog drops strobes and whole-well flashes (lightning, TV static, react-to-flash games, kick-punch music) so a well is less likely to trigger photosensitive epilepsy.

## If left and right are swapped

The app treats the **first** discovered port as the **right** well and the second as the **left** (that matches Linux ACM / by-path order on a Framework 16). Windows COM numbers and macOS `cu.usbmodem*` names can come up in a different order.

Click **Swap L/R** in the top bar. That flips the two modules and remembers it. **Reload** closes stale ports and rescans USB if you just moved them. You can still force it from the terminal:

```bash
python3 -m matrix_deck --swap
# Windows:
py -m matrix_deck --swap
```

Or pin the ports:

```bash
python3 -m matrix_deck --left /dev/cu.usbmodem2101 --right /dev/cu.usbmodem1101
py -m matrix_deck --left COM4 --right COM3
```

If a module is mounted upside down:

```bash
python3 -m matrix_deck --flip-left
python3 -m matrix_deck --flip-right
```

List what the computer can see:

```bash
python3 -m matrix_deck --list
py -m matrix_deck --list
```

## Run without installing

Simulate on any OS (no USB required):

```bash
python3 -m matrix_deck --simulate --host 127.0.0.1 --port 43173
py -m matrix_deck --simulate --host 127.0.0.1 --port 43173
```

On the laptop, omit `--simulate` so the wells update for real:

```bash
python3 -m matrix_deck --gui
./run --gui
```

The GUI binds to `127.0.0.1` so only your user can control the panels. Do not pass `--host 0.0.0.0` on a shared network. Default port is **43173**. If Chrome/Chromium/Edge is missing, the URL is printed and the background engine keeps running.

`--gui` starts a detached background engine when none is running, then opens the control window. Closing that window leaves the wells animating. Stop everything with **Quit** in the window or:

```bash
python3 -m matrix_deck --stop
python3 -m matrix_deck --status
# Windows:
py -m matrix_deck --stop
```

Linux systemd units that already run `matrix-deck --no-web` stay in the foreground under systemd; that path is unchanged.

## Development

```bash
python3 -m unittest discover -s tests -v
```

CI runs that on Python 3.11–3.13. See [CONTRIBUTING.md](CONTRIBUTING.md) to add an animation. Hardware protocol lives in `matrix_deck/protocol.py`; the serial driver is `matrix_deck/hardware.py` (POSIX termios on Linux/macOS, Win32 ctypes on Windows).

## License

[MIT](LICENSE). Be excellent to people who just unboxed a Framework.
