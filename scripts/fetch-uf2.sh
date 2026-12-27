#!/usr/bin/env bash
set -euo pipefail

ARTIFACT="stenomask-xiao-nrf52840-sense"
UF2_FILE="${ARTIFACT}.uf2"
OUT_DIR="${1:-.}"

RUN_ID="$(gh run list --workflow=build-firmware.yml --limit 1 --json databaseId --jq '.[0].databaseId')"
if [[ -z "${RUN_ID}" ]]; then
  echo "No build-firmware.yml runs found." >&2
  exit 1
fi

gh run watch "${RUN_ID}" --exit-status
mkdir -p "${OUT_DIR}"
gh run download "${RUN_ID}" --name "${ARTIFACT}" --dir "${OUT_DIR}" --clobber

UF2_PATH="${OUT_DIR}/${UF2_FILE}"
echo "Downloaded: ${UF2_PATH}"

for vol in /Volumes/XIAO-SENSE /Volumes/XIAO-BLE; do
  if [[ -d "${vol}" ]]; then
    echo "Flashing to ${vol}..."
    cp "${UF2_PATH}" "${vol}/"
    echo "Done."
    exit 0
  fi
done

echo "XIAO bootloader drive not mounted. Double-tap reset on the XIAO and copy ${UF2_PATH} to /Volumes/XIAO-SENSE."
