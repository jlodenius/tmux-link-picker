{
  tmuxPlugins,
  lib,
  makeWrapper,
  python3,
  tmux,
  stdenv,
  wl-clipboard,
  xclip,
  xdg-utils,
  pluginSrc ? lib.cleanSource ./.,
}:
tmuxPlugins.mkTmuxPlugin {
  pluginName = "tmux-link-picker";
  version = "0.2.0";
  rtpFilePath = "link-picker.tmux";
  src = pluginSrc;

  nativeBuildInputs = [makeWrapper];
  postInstall = ''
    wrapProgram "$target/picker.py" \
      --prefix PATH : ${lib.makeBinPath ([python3 tmux] ++ lib.optionals stdenv.hostPlatform.isLinux [wl-clipboard xclip xdg-utils])}
  '';

  meta.license = lib.licenses.mit;
}
