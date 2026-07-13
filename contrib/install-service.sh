#!/usr/bin/env bash
# Install and enable the mechrevo cooler background connector as a systemd service.
# The service starts at every boot and connects to the cooler once it is detected.
#
# Run with sudo:  sudo contrib/install-service.sh
set -euo pipefail

UNIT_NAME="mechrevo-cooler.service"
POLKIT_RULE="49-mechrevo-cooler.rules"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_UNIT="${SRC_DIR}/${UNIT_NAME}"
DEST_UNIT="/etc/systemd/system/${UNIT_NAME}"
SRC_RULE="${SRC_DIR}/${POLKIT_RULE}"
DEST_RULE="/etc/polkit-1/rules.d/${POLKIT_RULE}"

if [[ $EUID -ne 0 ]]; then
  echo "Please run as root: sudo ${BASH_SOURCE[0]}" >&2
  exit 1
fi

install -m 0644 "${SRC_UNIT}" "${DEST_UNIT}"
systemctl daemon-reload
systemctl enable "${UNIT_NAME}"

# Let the GUI start/stop the service without a password so it can hand the
# single BLE connection back and forth with the daemon automatically.
if [[ -d /etc/polkit-1/rules.d ]]; then
  install -m 0644 "${SRC_RULE}" "${DEST_RULE}"
  echo "Installed polkit rule ${DEST_RULE}."
else
  echo "WARNING: /etc/polkit-1/rules.d not found; the GUI may prompt for a" >&2
  echo "         password when it stops/starts the service." >&2
fi

echo "Installed and enabled ${UNIT_NAME}."
echo "It will start on the next boot. To start it now (make sure the GUI is closed):"
echo "  sudo systemctl start ${UNIT_NAME}"
echo "Follow logs with:  journalctl -u ${UNIT_NAME} -f"
