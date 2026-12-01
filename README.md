# fast-folder
A simple CLI tool to navigate to saved locations faster.

## Requirements
- Windows with PowerShell

## Install
1. Download the latest `fast-folder-windows.zip` from the
   [Releases](../../releases) page and extract it (anywhere, even a Downloads
   folder).
2. Double-click `fast-folder.exe`. It copies itself and `ff.ps1` to
   `%LOCALAPPDATA%\fast-folder` and adds the dot-source line to your
   `$PROFILE` automatically.
3. Open a new PowerShell window (or run `. $PROFILE`) and `ff` is available.

### Running from source (development)
If you'd rather run from a cloned copy of the repo, set up the Python
environment first — [uv](https://docs.astral.sh/uv/) is recommended
(`uv sync`), but any package manager works as long as `fast-folder` is
runnable, since `scripts\ff.ps1` falls back to
`uv run --project <repo path> fast-folder` when no `fast-folder.exe` sits
next to it.

Then run the setup script from the repo root to wire up your `$PROFILE`:

```powershell
.\scripts\dev-setup.ps1
```

It adds the dot-source line for `scripts\ff.ps1` to your `$PROFILE`. Open a
new PowerShell window (or run `. $PROFILE`) and `ff` is available.

## Usage
```powershell
ff                     # pick a saved location from an interactive menu
ff save                # save the current directory under its folder name
ff save <name>         # save the current directory under <name>
ff save --all          # save every subfolder under its folder name (-a for short), skipping ones already saved
ff <name>              # jump to the directory saved as <name>
ff go <name>           # jump to the directory saved as <name> (explicit form)
ff remove              # pick one or more saved locations to remove from a menu
ff remove <name>       # remove a saved location
ff rename              # pick a saved location from a menu and enter a new name (empty = folder name)
ff rename <old>        # prompt for a new name (empty = folder name)
ff rename <old> <new>  # rename a saved location to <new>
ff list                # list all saved locations, alphabetically
ff menu                # pick a saved location from an interactive menu
ff install             # copy fast-folder to a permanent location and wire up your PowerShell profile
```

`save`, `remove`, `rename`, `list`, `menu`, `go`, and `install` are reserved words and
cannot be used as location names.

### Fuzzy name matching
You don't have to type a saved name exactly. `ff <name>`, `ff remove <name>` and
`ff rename <name>` score every saved name against what you typed and pick the best one, so partial
names, wrong casing, and typos all work. When several names tie, you get a menu
to pick from — except when they all point at the same folder, in which case
`ff <name>` just jumps there.

Saved locations are stored in `%USERPROFILE%\.ff\locations.json`.
