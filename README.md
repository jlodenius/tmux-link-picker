# tmux-link-picker

Copy or open links and file paths from the current tmux pane. A compact, searchable popup
shows recent targets first, including targets in the last 2,000 lines of scrollback.

| Key after prefix | Action        |
| ---------------- | ------------- |
| `f`              | Open a target |
| `F`              | Copy a target |

Type to filter and press Enter, or press Tab and then a displayed hint key. Esc closes the
picker. This plugin doesn't change tmux copy mode.

It recognizes HTTP(S) links, local `file:///` URLs, and existing files or directories.
Paths with spaces should be quoted or backticked. Relative paths are resolved against
the pane's current directory, not its historical working directories. Copy preserves the
displayed path; open uses the resolved path. Use angle brackets or backticks around URLs
whose final punctuation is part of the URL.

## Install

Requirements: tmux 3.4+, Python 3, and fzf 0.60+. Clipboard helpers are `wl-copy` on
Wayland, `xclip` on X11, or `pbcopy` on macOS. Without one, copy uses a tmux buffer.
Opening uses `xdg-open` on Linux and `open` on macOS.

### TPM

Add this before TPM's initialization in `tmux.conf`, replacing `YOUR_GITHUB_USER`:

```tmux
set -g @plugin 'YOUR_GITHUB_USER/tmux-link-picker'
```

Reload `tmux.conf`, then press your prefix followed by capital I.

### Manual

Clone the repository, then add this to `tmux.conf` with the path to your checkout:

```tmux
run-shell "$HOME/src/tmux-link-picker/link-picker.tmux"
```

### Nix / Home Manager

Add the plugin as a non-flake input:

```nix
inputs.tmux-link-picker = {
  url = "github:YOUR_GITHUB_USER/tmux-link-picker";
  flake = false;
};
```

Add it to your Home Manager tmux plugin list:

```nix
programs.tmux.plugins = [
  {
    plugin = pkgs.callPackage "${inputs.tmux-link-picker}/package.nix" {
      pluginSrc = inputs.tmux-link-picker;
    };
    extraConfig = ''
      set -g @link-picker-open-key f
      set -g @link-picker-copy-key F
    '';
  }
];
```

The package includes its runtime dependencies. Remove any other bindings for those keys
or choose different keys below.

## Configure

Set options before loading the plugin. Use `off` to skip a binding at load time;
if that key was already bound in the running server, unbind it once or start a new server.

```tmux
set -g @link-picker-open-key f
set -g @link-picker-copy-key F
set -g @link-picker-opener helium-open
set -g @link-picker-color 'fg:#cdd6f4,bg:#1e1e2e,fg+:#cdd6f4,bg+:#313244,hl:#89b4fa,hl+:#89b4fa,prompt:#94e2d5,pointer:#f9e2af'
```

The opener is an executable name or path, not a shell command. Leave the color option
unset to use fzf's default colors. The popup border inherits tmux's popup styling.

## Test

```sh
python3 -m unittest -v
```
