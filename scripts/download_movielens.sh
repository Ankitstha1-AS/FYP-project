#!/usr/bin/env bash
# Download and unpack MovieLens datasets into ml/data/raw/ (AGENTS.md §7.1).
#
# Usage: scripts/download_movielens.sh [small|1m|25m]...   (default: small)
#
# Each zip is resumable (curl -C -), unpacked to ml/data/raw/<name>/ and its
# SHA-256 is written to ml/data/raw/<name>.sha256. Existing folders are skipped.
set -euo pipefail

BASE_URL="https://files.grouplens.org/datasets/movielens"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RAW_DIR="${REPO_ROOT}/ml/data/raw"

declare -A DATASET_NAMES=(
  [small]="ml-latest-small"
  [1m]="ml-1m"
  [25m]="ml-25m"
)

usage() {
  echo "usage: $(basename "$0") [small|1m|25m]...  (default: small)" >&2
}

download_one() {
  local key="$1"
  local name="${DATASET_NAMES[$key]}"
  local zip="${RAW_DIR}/${name}.zip"

  if [[ -d "${RAW_DIR}/${name}" ]]; then
    echo "[skip] ${name} already extracted in ${RAW_DIR}/${name}"
    return 0
  fi

  echo "[get ] ${BASE_URL}/${name}.zip"
  curl -fL --retry 3 -C - -o "${zip}" "${BASE_URL}/${name}.zip"

  sha256sum "${zip}" | awk '{print $1}' > "${RAW_DIR}/${name}.sha256"
  echo "[sha ] $(cat "${RAW_DIR}/${name}.sha256")  ${name}.zip"

  echo "[unzip] ${name}"
  unzip -q -o "${zip}" -d "${RAW_DIR}"
  echo "[done] ${RAW_DIR}/${name}"
}

main() {
  if [[ $# -eq 0 ]]; then
    set -- small
  fi

  local key
  for key in "$@"; do
    if [[ -z "${DATASET_NAMES[$key]+x}" ]]; then
      echo "unknown dataset: ${key}" >&2
      usage
      exit 2
    fi
  done

  mkdir -p "${RAW_DIR}"
  for key in "$@"; do
    download_one "${key}"
  done
}

main "$@"
