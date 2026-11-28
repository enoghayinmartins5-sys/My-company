"""
Shell integration.

Installs an idempotent block into ~/.bashrc, ~/.zshrc and (if present)
~/.config/fish/config.fish, giving every terminal:

    Install https://github.com/<you>/<repo>     # install / upgrade / repair
    omnicorp demo                              # run the company
    omni project "cut inference cost 60%"

The `Install` function is the one the README promises: capital I, repo link in
front, nothing else to remember.
"""
from __future__ import annotations

from pathlib import Path

MARK_BEGIN = "# >>> omnicorp >>>"
MARK_END = "# <<< omnicorp <<<"

POSIX_BLOCK = f"""{MARK_BEGIN}
export OMNICORP_HOME="$HOME/.omnicorp"
case ":$PATH:" in *":$OMNICORP_HOME/bin:"*) ;; *) export PATH="$OMNICORP_HOME/bin:$PATH";; esac
Install() {{ python3 "$OMNICORP_HOME/install_omnicorp.py" "$@"; }}
omnicorp() {{ "$OMNICORP_HOME/bin/omnicorp" "$@"; }}
omni() {{ "$OMNICORP_HOME/bin/omnicorp" "$@"; }}
{MARK_END}"""

FISH_BLOCK = f"""{MARK_BEGIN}
set -gx OMNICORP_HOME "$HOME/.omnicorp"
contains "$OMNICORP_HOME/bin" $PATH; or set -gx PATH "$OMNICORP_HOME/bin" $PATH
function Install
    python3 "$OMNICORP_HOME/install_omnicorp.py" $argv
end
function omnicorp
    "$OMNICORP_HOME/bin/omnicorp" $argv
end
function omni
    "$OMNICORP_HOME/bin/omnicorp" $argv
end
{MARK_END}"""


def _strip_block(text: str) -> str:
    if MARK_BEGIN not in text:
        return text
    out, keep = [], True
    for line in text.splitlines():
        if line.strip() == MARK_BEGIN:
            keep = False
            continue
        if line.strip() == MARK_END:
            keep = True
            continue
        if keep:
            out.append(line)
    return "\n".join(out).rstrip() + "\n"


def _write_block(path: Path, block: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text() if path.exists() else ""
    cleaned = _strip_block(existing)
    if cleaned and not cleaned.endswith("\n"):
        cleaned += "\n"
    path.write_text(cleaned + ("\n" if cleaned else "") + block + "\n")
    return True


def install_shell_hooks(home: Path | None = None) -> list[str]:
    home = Path(home or Path.home())
    written: list[str] = []
    for name in (".bashrc", ".zshrc", ".bash_profile", ".profile"):
        target = home / name
        if name in (".bashrc", ".zshrc") or (target.exists() and name == ".profile"):
            _write_block(target, POSIX_BLOCK)
            written.append(str(target))
    fish = home / ".config" / "fish" / "config.fish"
    if fish.parent.exists():
        _write_block(fish, FISH_BLOCK)
        written.append(str(fish))
    return written


def remove_shell_hooks(home: Path | None = None) -> list[str]:
    home = Path(home or Path.home())
    touched: list[str] = []
    for target in (home / ".bashrc", home / ".zshrc", home / ".bash_profile",
                   home / ".profile", home / ".config" / "fish" / "config.fish"):
        if target.exists() and MARK_BEGIN in target.read_text():
            target.write_text(_strip_block(target.read_text()))
            touched.append(str(target))
    return touched


def block() -> str:
    return POSIX_BLOCK
