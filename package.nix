{
  tmuxPlugins,
  lib,
  makeWrapper,
  python3,
  fzf,
  tmux,
  stdenv,
  wl-clipboard,
  xclip,
  xdg-utils,
  pluginSrc ? lib.cleanSource ./.,
}:
tmuxPlugins.mkTmuxPlugin {
  pluginName = "tmux-link-picker";
  version = "0.1.0";
  rtpFilePath = "link-picker.tmux";
  src = pluginSrc;

  nativeBuildInputs = [makeWrapper];
  postInstall = ''
    wrapProgram "$target/picker.py" \
      --prefix PATH : ${lib.makeBinPath ([python3 fzf tmux] ++ lib.optionals stdenv.hostPlatform.isLinux [wl-clipboard xclip xdg-utils])}
  '';

  meta.license = lib.licenses.mit;
}
