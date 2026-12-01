from __future__ import annotations

import os
import sys
from collections.abc import Iterable
from pathlib import Path

import questionary
import typer

from handoff import write_target
from installer import install as run_install
from installer import is_launched_by_double_click
from matching import ambiguous_matches, is_clear_winner, rank
from storage import load_locations, save_locations

RESERVED_NAMES = {"save", "remove", "rename", "list", "menu", "go", "install"}

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    context_settings={"help_option_names": ["-h", "--help"]},
    help="Save and jump to folder locations.",
)


def sorted_names(locations: dict[str, str]) -> list[str]:
    """Saved names in alphabetical order, ignoring case."""
    return sorted(locations, key=str.lower)


def same_path(paths: Iterable[str]) -> bool:
    """True when every path points at the same directory, ignoring case and separators."""
    normalised = {os.path.normcase(os.path.normpath(path)) for path in paths}
    return len(normalised) == 1


def resolve_name(query: str, locations: dict[str, str], *, path_only: bool = False) -> str:
    """Turn user input into a saved name, tolerating typos and partial names.

    Exits with an error when nothing matches, and prompts to disambiguate when
    several saved names are equally plausible. With PATH_ONLY, rival names that
    all point at the same directory are not worth asking about, so the best one
    wins outright.
    """
    if query in locations:
        return query

    matches = rank(query, locations)
    if not matches:
        typer.echo(f"No saved location matching '{query}'. Use 'ff list' to see what's saved.", err=True)
        raise typer.Exit(1)

    candidates = ambiguous_matches(matches)

    if is_clear_winner(matches) or (path_only and same_path(locations[name] for name in candidates)):
        best = matches[0][0]
        if best != query:
            typer.echo(f"Matched '{best}'.")
        return best

    choices = [questionary.Choice(title=f"{name}  ->  {locations[name]}", value=name) for name in candidates]
    selected = questionary.select(f"Several matches for '{query}':", choices=choices).ask()
    if selected is None:
        raise typer.Exit(0)
    return selected


def save_all_subfolders() -> None:
    """Save every subfolder of the current directory under its folder name, skipping ones already saved."""
    locations = load_locations()
    saved_paths = {os.path.normcase(os.path.normpath(path)) for path in locations.values()}
    subfolders = sorted((entry for entry in Path.cwd().iterdir() if entry.is_dir()), key=lambda entry: entry.name.lower())

    added: list[str] = []
    for folder in subfolders:
        path = str(folder)
        name = folder.name
        if os.path.normcase(os.path.normpath(path)) in saved_paths:
            continue
        if name in RESERVED_NAMES:
            typer.echo(f"Skipped {path}: '{name}' is a reserved command name.", err=True)
            continue
        if name in locations:
            typer.echo(f"Skipped {path}: '{name}' already points to {locations[name]}.", err=True)
            continue
        locations[name] = path
        added.append(name)

    if not added:
        typer.echo("No new folders to save.")
        return

    save_locations(locations)
    for name in added:
        typer.echo(f"Saved '{name}' -> {locations[name]}")


@app.command()
def save(
    name: str = typer.Argument(None),
    all_folders: bool = typer.Option(False, "--all", "-a", help="Save every subfolder under its folder name."),
) -> None:
    """Save the current directory under NAME. Defaults to the current folder's name."""
    if all_folders:
        if name is not None:
            typer.echo("'--all' saves subfolders under their own names, so it doesn't take a NAME.", err=True)
            raise typer.Exit(1)
        save_all_subfolders()
        return

    current_path = str(Path.cwd())

    if name is None:
        name = Path.cwd().name

    if name in RESERVED_NAMES:
        typer.echo(f"'{name}' is a reserved command name, pick another.", err=True)
        raise typer.Exit(1)

    locations = load_locations()

    if name in locations:
        overwrite = typer.confirm(f"'{name}' already points to {locations[name]}. Overwrite?")
        if not overwrite:
            typer.echo("Cancelled.")
            raise typer.Exit(0)

    locations[name] = current_path
    save_locations(locations)
    typer.echo(f"Saved '{name}' -> {current_path}")


def location_choices(locations: dict[str, str]) -> list[questionary.Choice]:
    """One menu entry per saved location, alphabetically."""
    return [questionary.Choice(title=f"{name}  ->  {locations[name]}", value=name) for name in sorted_names(locations)]


def remove_from_menu(locations: dict[str, str]) -> None:
    """Let the user tick any number of saved locations and remove them."""
    if not locations:
        typer.echo("No locations saved yet. Use 'ff save <name>' to add one.")
        return

    selected = questionary.checkbox(
        "Select locations to remove (space to toggle, enter to confirm):",
        choices=location_choices(locations),
    ).ask()
    if not selected:
        typer.echo("Nothing removed.")
        raise typer.Exit(0)

    for name in selected:
        del locations[name]
    save_locations(locations)
    for name in selected:
        typer.echo(f"Removed '{name}'.")


@app.command()
def remove(name: str = typer.Argument(None)) -> None:
    """Remove a saved location by NAME, or pick several from a menu when NAME is omitted."""
    locations = load_locations()
    if name is None:
        remove_from_menu(locations)
        return

    resolved = resolve_name(name, locations)

    if resolved != name and not typer.confirm(f"Remove '{resolved}' ({locations[resolved]})?"):
        typer.echo("Cancelled.")
        raise typer.Exit(0)

    del locations[resolved]
    save_locations(locations)
    typer.echo(f"Removed '{resolved}'.")


@app.command()
def rename(old: str = typer.Argument(None), new: str = typer.Argument(None)) -> None:
    """Rename the saved location OLD to NEW. Prompts for NEW when omitted; an empty answer uses the folder name."""
    locations = load_locations()
    if not locations:
        typer.echo("No locations saved yet. Use 'ff save <name>' to add one.")
        return

    if old is None:
        old = questionary.select("Rename which location?", choices=location_choices(locations)).ask()
        if old is None:
            raise typer.Exit(0)
    else:
        old = resolve_name(old, locations)

    if new is None:
        folder_name = Path(locations[old]).name
        hint = f" (leave empty for '{folder_name}')" if folder_name else ""
        new = questionary.text(f"New name for '{old}'{hint}:").ask()
        if new is None:
            raise typer.Exit(0)
        new = new.strip() or folder_name
        if not new:
            typer.echo(f"'{locations[old]}' has no folder name to use, pass a new name.", err=True)
            raise typer.Exit(1)

    if new == old:
        typer.echo("Name unchanged.")
        return

    if new in RESERVED_NAMES:
        typer.echo(f"'{new}' is a reserved command name, pick another.", err=True)
        raise typer.Exit(1)

    if new in locations:
        overwrite = typer.confirm(f"'{new}' already points to {locations[new]}. Overwrite?")
        if not overwrite:
            typer.echo("Cancelled.")
            raise typer.Exit(0)

    locations[new] = locations.pop(old)
    save_locations(locations)
    typer.echo(f"Renamed '{old}' -> '{new}'.")


@app.command(name="list")
def list_locations() -> None:
    """List all saved locations, alphabetically."""
    locations = load_locations()
    if not locations:
        typer.echo("No locations saved yet. Use 'ff save <name>' to add one.")
        return

    name_width = max(len(name) for name in locations)
    for name in sorted_names(locations):
        path = locations[name]
        suffix = "" if Path(path).is_dir() else "  (missing)"
        typer.echo(f"{name.ljust(name_width)}  {path}{suffix}")


@app.command()
def menu() -> None:
    """Pick a saved location from an interactive menu and jump to it."""
    locations = load_locations()
    if not locations:
        typer.echo("No locations saved yet. Use 'ff save <name>' to add one.")
        return

    selected = questionary.select("Jump to:", choices=location_choices(locations)).ask()
    if selected is None:
        raise typer.Exit(0)

    write_target(Path(locations[selected]))


@app.command()
def go(name: str) -> None:
    """Resolve NAME and hand its path off to the shell wrapper."""
    locations = load_locations()
    if not locations:
        typer.echo("No locations saved yet. Use 'ff save <name>' to add one.")
        raise typer.Exit(1)

    write_target(Path(locations[resolve_name(name, locations, path_only=True)]))


@app.command()
def install() -> None:
    """Copy fast-folder to a permanent location and wire up your PowerShell profile."""
    run_install()


def main() -> None:
    args = sys.argv[1:]
    if not args and is_launched_by_double_click():
        run_install()
        input("\nPress Enter to exit...")
        return
    if not args:
        sys.argv = [sys.argv[0], "menu"]
    elif args[0] not in RESERVED_NAMES and not args[0].startswith("-"):
        sys.argv = [sys.argv[0], "go", *args]
    app()


if __name__ == "__main__":
    main()
