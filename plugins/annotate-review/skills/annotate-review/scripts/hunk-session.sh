#!/usr/bin/env bash
# hunk-session.sh: install hunk and open an annotated hunk review in a new terminal.
#
# Subcommands
#   check                         Print the hunk version (exit 0) or the available
#                                 installers (exit 3 when hunk is missing).
#   install <brew|mise>           Install hunk with Homebrew or mise.
#   command [options] -- <args>   Print the shell command that `open` would run.
#   open    [options] -- <args>   Open the review in a new iTerm2 tab/window
#                                 (fallback Terminal.app) and wait for the session.
#
# Options for command/open
#   --repo <dir>      Repository directory the review runs in (default: $PWD).
#   --notes <file>    hunk agent-context sidecar (JSON) that sets the file order.
#   --no-wait         open: do not wait for the hunk session to register.
#
# <args> are the hunk review arguments, for example
#   diff                      working tree incl. untracked files
#   diff --staged             staged changes
#   diff main...HEAD          branch against merge base
#   show <commit>             one commit
#   gh pr 123                 a GitHub pull request (no checkout needed)
#
# Exit codes: 0 ok, 2 usage error, 3 hunk not installed, 4 no supported terminal
# (the command is printed so the user can run it), 5 session did not register in time.

set -euo pipefail

die() { echo "hunk-session: $*" >&2; exit 2; }

cmd_check() {
  if command -v hunk >/dev/null 2>&1; then
    echo "installed: $(hunk --version 2>/dev/null || echo unknown)"
    return 0
  fi
  echo "hunk is not installed."
  local installers=()
  command -v brew >/dev/null 2>&1 && installers+=("brew")
  command -v mise >/dev/null 2>&1 && installers+=("mise")
  if ((${#installers[@]})); then
    echo "available installers: ${installers[*]}"
  else
    echo "available installers: none (see https://hunk.dev/docs/start/install/)"
  fi
  return 3
}

cmd_install() {
  case "${1:-}" in
    brew) brew install hunk ;;
    mise) mise use -g hunk ;;
    *) die "install expects 'brew' or 'mise'" ;;
  esac
  hash -r
  if command -v hunk >/dev/null 2>&1; then
    hunk --version
  else
    echo "installed, but 'hunk' is not on PATH in this shell (mise: run 'mise activate' in your shell rc)." >&2
  fi
}

# Parses --repo/--notes/--no-wait, then everything after `--` into HUNK_ARGS.
parse_open_args() {
  REPO="$PWD"; NOTES=""; WAIT=1; HUNK_ARGS=()
  while (($#)); do
    case "$1" in
      --repo) REPO="${2:?--repo needs a value}"; shift 2 ;;
      --notes) NOTES="${2:?--notes needs a value}"; shift 2 ;;
      --no-wait) WAIT=0; shift ;;
      --) shift; HUNK_ARGS=("$@"); break ;;
      *) die "unknown option '$1' (hunk arguments go after --)" ;;
    esac
  done
  ((${#HUNK_ARGS[@]})) || die "missing hunk arguments after --"
  [[ -d "$REPO" ]] || die "repo directory not found: $REPO"
  REPO="$(cd "$REPO" && pwd -P)"
  if [[ -n "$NOTES" ]]; then
    [[ -f "$NOTES" ]] || die "notes file not found: $NOTES"
    NOTES="$(cd "$(dirname "$NOTES")" && pwd -P)/$(basename "$NOTES")"
  fi
}

# Builds the full hunk invocation as a single, shell-quoted string.
build_command() {
  local review=() extra=()
  [[ -n "$NOTES" ]] && extra+=(--agent-context "$NOTES")
  extra+=(--agent-notes)

  case "${HUNK_ARGS[0]}" in
    gh)
      # `hunk gh ...` passes review options to the patch view after a `--`.
      review=("${HUNK_ARGS[@]}")
      local has_sep=0 a
      for a in "${HUNK_ARGS[@]}"; do [[ "$a" == "--" ]] && has_sep=1; done
      ((has_sep)) || review+=(--)
      review+=("${extra[@]}")
      ;;
    diff | show)
      # --watch reloads on code changes and when the notes file is rewritten.
      review=("${HUNK_ARGS[@]}" "${extra[@]}" --watch)
      ;;
    *)
      review=("${HUNK_ARGS[@]}" "${extra[@]}")
      ;;
  esac

  local quoted=() a prefix=""
  for a in hunk "${review[@]}"; do quoted+=("$(printf '%q' "$a")"); done
  # Private repos need a token for `hunk gh`. The shell resolves it at run time from
  # GH_TOKEN, GITHUB_TOKEN or the gh login, so the token never appears in the command text.
  if [[ "${HUNK_ARGS[0]}" == "gh" ]]; then
    # shellcheck disable=SC2016  # expanded by the target shell, not here
    prefix='export GH_TOKEN="${GH_TOKEN:-${GITHUB_TOKEN:-$(gh auth token 2>/dev/null)}}" && '
  fi
  printf 'cd %q && %s%s' "$REPO" "$prefix" "${quoted[*]}"
}

# Runs the command in iTerm2 (new tab when already inside iTerm2, else a new window)
# or Terminal.app. The command is typed into a login shell so PATH from mise/brew applies,
# and the shell stays open after hunk exits. The command reaches AppleScript as argv,
# so no AppleScript string escaping is needed.
launch_terminal() {
  local shell_cmd="$1"
  if [[ "$(uname -s)" != "Darwin" ]]; then
    return 4
  fi
  if open -Ra iTerm >/dev/null 2>&1; then
    local mode="window"
    [[ "${TERM_PROGRAM:-}" == "iTerm.app" ]] && mode="tab"
    osascript - "$shell_cmd" "$mode" <<'APPLESCRIPT' >/dev/null
on run argv
  set shellCmd to item 1 of argv
  set openMode to item 2 of argv
  tell application "iTerm"
    activate
    if openMode is "tab" and (count of windows) > 0 then
      tell current window to set newTab to (create tab with default profile)
      set targetSession to current session of newTab
    else
      set newWindow to (create window with default profile)
      set targetSession to current session of newWindow
    end if
    tell targetSession to write text shellCmd
  end tell
end run
APPLESCRIPT
    echo "opened in iTerm2 ($mode)"
  elif [[ -d "/System/Applications/Utilities/Terminal.app" || -d "/Applications/Utilities/Terminal.app" ]]; then
    osascript - "$shell_cmd" <<'APPLESCRIPT' >/dev/null
on run argv
  tell application "Terminal"
    activate
    do script (item 1 of argv)
  end tell
end run
APPLESCRIPT
    echo "opened in Terminal.app (iTerm2 not found)"
  else
    return 4
  fi
}

# Waits until a live hunk session for the repo is registered with the local daemon.
wait_for_session() {
  local i
  for ((i = 0; i < 30; i++)); do
    if hunk session get --repo "$REPO" >/dev/null 2>&1; then
      echo "hunk session is live for $REPO"
      return 0
    fi
    sleep 0.5
  done
  echo "hunk session did not register within 15s." >&2
  echo "If hunk is visibly running, the agent sandbox may block loopback access to the hunk daemon." >&2
  return 5
}

main() {
  local sub="${1:-}"; shift || true
  case "$sub" in
    check) cmd_check ;;
    install) cmd_install "$@" ;;
    command)
      parse_open_args "$@"
      build_command; echo
      ;;
    open)
      command -v hunk >/dev/null 2>&1 || { cmd_check; exit 3; }
      parse_open_args "$@"
      local shell_cmd; shell_cmd="$(build_command)"
      echo "command: $shell_cmd"
      if ! launch_terminal "$shell_cmd"; then
        echo "No supported terminal (needs macOS with iTerm2 or Terminal.app). Run the command above yourself." >&2
        exit 4
      fi
      if ((WAIT)); then wait_for_session; fi
      ;;
    "" | -h | --help) sed -n '2,27p' "$0" | sed 's/^# \{0,1\}//' ;;
    *) die "unknown subcommand '$sub' (try --help)" ;;
  esac
}

main "$@"
