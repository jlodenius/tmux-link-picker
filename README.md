# tmux-link-picker

Open or copy links and paths from the active pane and its scrollback.

| Key          | Action        |
| ------------ | ------------- |
| Prefix + `f` | Open a target |
| Prefix + `F` | Copy a target |

Type to filter, press **Enter** to select, **Tab** for hint keys, or **Esc** to close.
Supports HTTP(S), `file:///` URLs, and existing files and directories. Quote or backtick
paths with spaces. Relative paths resolve against the pane’s current directory.

## Install

Requires tmux 3.4+, Python 3, and fzf 0.60+. The Nix package supplies the picker’s runtime
dependencies. For TPM or manual installs, make sure `python3` and `fzf` are on tmux’s `PATH`.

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
set -g @link-picker-color 'prompt:#89b4fa,pointer:#f9e2af'
```

Use `off` to skip a binding. The opener must be an executable, not a shell command.
`@link-picker-color` accepts an fzf `--color` value.
