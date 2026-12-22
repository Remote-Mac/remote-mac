#!/bin/zsh
# Installs the remote-mac-daemon on this Mac.
#   ./setup.zsh              part 1: install and set up RustDesk
#   ./setup.zsh --download   part 2: download files
#   ./setup.zsh --install    part 3: install and start the daemon
#   ./setup.zsh --clean      part 4: remove temporary files and this script
emulate -L zsh
setopt errexit nounset pipefail

DOMAIN="rm.lesolas.dev"
REVERSE_DOMAIN="dev.lesolas.rm"

WORK_DIR="$HOME/.remote-mac-setup"
INSTALL_DIR="/Library/Application Support/$REVERSE_DOMAIN"
PLIST_DIR="/Library/LaunchDaemons"
BINARY_NAME="remote-mac-daemon"
SCRIPT_PATH="${0:A}"

OS="darwin"

case "$(uname -m)" in
  x86_64) ARCH="amd64" ;;
  arm64)  ARCH="arm64" ;;
  *) print -u2 "Unsupported architecture: $(uname -m)"; exit 1 ;;
esac

fetch() {
  print "Downloading $1"

  curl --fail --silent --show-error --location \
    --output "$WORK_DIR/$2" "https://$DOMAIN/download/$1"
}

part1() {
  open "https://rustdesk.com/download"

  cat <<EOF
RustDesk setup (opened rustdesk.com/download in your browser):
  1. Download and install the binary matching this Mac's architecture.
  2. Launch RustDesk and, in System Settings > Privacy & Security, grant it:
    - Screen & System Audio Recording
    - Accessibility
  3. In the RustDesk app, install the system service so it starts on boot.
  4. Check "Login Items & Extensions" to confirm RustDesk is allowed to run in the background.

Then run:  $SCRIPT_PATH --download
EOF
}

part2() {
  mkdir -p "$WORK_DIR"
  chmod 700 "$WORK_DIR"

  fetch "remote-mac-daemon-$OS-$ARCH" "$BINARY_NAME"
  fetch "$REVERSE_DOMAIN.plist" "$REVERSE_DOMAIN.plist"
  fetch "config.json.example" "config.json"

  cat <<EOF

Done. Files are in $WORK_DIR.
Edit $WORK_DIR/config.json and fill in the values for this machine.

Then run:  $SCRIPT_PATH --install
EOF
}

part3() {
  [[ -d "$WORK_DIR" ]] || { print -u2 "First run $SCRIPT_PATH --download."; exit 1 }
  cd "$WORK_DIR"

  sudo -v  # ask for the password once, up front

  chmod +x "$BINARY_NAME"

  sudo launchctl bootout system "$PLIST_DIR/$REVERSE_DOMAIN.plist" 2>/dev/null || true

  sudo install -d -o root -g wheel -m 700 "$INSTALL_DIR"
  sudo install -o root -g wheel -m 600 -v "config.json" "$INSTALL_DIR/"
  sudo install -o root -g wheel -m 700 -v "$BINARY_NAME" "$INSTALL_DIR/"
  sudo install -o root -g wheel -m 600 -v "$REVERSE_DOMAIN.plist" "$PLIST_DIR/"

  sudo launchctl bootstrap system "$PLIST_DIR/$REVERSE_DOMAIN.plist"

  sudo pmset -a sleep 0 autorestart 1

  cat <<EOF

Done. The daemon is loaded.

Confirm that this machine shows up as connected on the server.

Then run:  $SCRIPT_PATH --clean
EOF
}

part4() {
  rm -rf -- "$WORK_DIR"
  print "Removed $WORK_DIR"

  rm -f -- "$SCRIPT_PATH"
  print "Removed $SCRIPT_PATH"
}

case "${1:-}" in
  "")          part1 ;;
  --download)  part2 ;;
  --install)   part3 ;;
  --clean)     part4 ;;
  *) print -u2 "Usage: ${0:t} [--download | --install | --clean]"; exit 1 ;;
esac
