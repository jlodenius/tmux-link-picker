# tmux-link-picker

Vimium-style hints for links and paths visible in the active tmux pane.

| Key          | Action        |
| ------------ | ------------- |
| Prefix + `f` | Open a target |
| Prefix + `F` | Copy a target |

Type the highlighted hint to act immediately. Press **Esc** to cancel.
Supports HTTP(S), `file:///` URLs, and existing files and directories. Quote or backtick
paths with spaces. Use `./dir`, `dir/`, or a quoted name for a directory.
Relative paths resolve against the pane’s current directory.

## Install

Requires tmux 3.4+ and Python 3.10+. The Nix package supplies its runtime
dependencies. For TPM or manual installs, make sure `python3` is on tmux’s `PATH`.

- **Copy:** `wl-copy` on Wayland, `xclip` on X11, or `pbcopy` on macOS. Without a helper,
  the picker copies to a tmux buffer.
- **Open:** `xdg-open` on Linux or `open` on macOS, unless you configure another opener.

### TPM

Add this to `tmux.conf` before TPM’s initialization line:

```tmux
set -g @plugin 'jlodenius/tmux-link-picker'
```

Reload your config (`tmux source-file ~/.tmux.conf`, or use your config’s path), then press
**Prefix + `I`** to install.

### Manual

```sh
git clone https://github.com/jlodenius/tmux-link-picker.git ~/.tmux/plugins/tmux-link-picker
```

Add this to `tmux.conf` and reload it:

```tmux
run-shell '~/.tmux/plugins/tmux-link-picker/link-picker.tmux'
```

### Nix / Home Manager

Add to `flake.nix`:

```nix
inputs.tmux-link-picker = {
  url = "github:jlodenius/tmux-link-picker/master";
  flake = false;
};
```

In your Home Manager config, with the flake’s `inputs` in scope, add the package to your
`programs.tmux.plugins` list:

```nix
programs.tmux.plugins = [
  (pkgs.callPackage "${inputs.tmux-link-picker}/package.nix" {})
];
```

Run `home-manager switch --flake .` for standalone Home Manager, or rebuild NixOS if you
use the Home Manager NixOS module. Reload the running tmux server’s config afterward.

## Configure

Set these options before loading the plugin. The default keys are `f` and `F`.

```tmux
set -g @link-picker-open-key f
set -g @link-picker-copy-key F
set -g @link-picker-opener helium-open
set -g @link-picker-hint-fg '#292522'
set -g @link-picker-hint-bg '#EBC06D'
```

Use `off` to skip a binding. The opener must be an executable, not a shell command.
