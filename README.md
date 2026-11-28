# tmux-link-picker

**Prefix + `f`** opens a link or path from the current pane; **Prefix + `F`** copies it.
Type to filter, press **Enter** to select, **Tab** for hint keys, or **Esc** to close.

## Install

Requires tmux 3.4+, Python 3, and fzf 0.60+. Copy uses `wl-copy`, `xclip`, or `pbcopy`
when available, otherwise a tmux buffer. Open uses `xdg-open` or macOS `open`.

**TPM:** Add `set -g @plugin 'jlodenius/tmux-link-picker'` and install with Prefix + `I`.

**Manual:** Clone the repo and add `run-shell '/path/to/tmux-link-picker/link-picker.tmux'`
to `tmux.conf`.

**Home Manager:** Add `github:jlodenius/tmux-link-picker/master` as a non-flake input,
then add `(pkgs.callPackage "${inputs.tmux-link-picker}/package.nix" {})` to
`programs.tmux.plugins`.

Optional tmux settings: `@link-picker-open-key`, `@link-picker-copy-key`,
`@link-picker-opener` (executable), and `@link-picker-color` (fzf color spec).
