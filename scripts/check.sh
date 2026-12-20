#!/usr/bin/env bash
set -euo pipefail

# Always run from repo root so subdirectory invocations never skip guards.
REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT"

export PYTHONDONTWRITEBYTECODE=1

LIST="scripts/protected-paths.txt"
SHADOW_DIRS=(".agent" "_agents" "_agent")
CORE_PATHS=(".agents" ".github" ".githooks" "scripts/check.sh" "scripts/protected-paths.txt" "REVIEW.md")

resolve_base() {
  local b
  for b in "${GUARD_BASE:-}" "${AW_BASE:-}"; do
    if [ -n "$b" ] && git rev-parse --verify -q "${b}^{commit}" >/dev/null 2>&1; then
      git rev-parse --verify -q "${b}^{commit}"
      return 0
    fi
  done
  if git rev-parse --verify -q "refs/remotes/origin/HEAD" >/dev/null 2>&1; then
    git merge-base HEAD "refs/remotes/origin/HEAD"
    return 0
  fi
  local ref
  for ref in "refs/remotes/origin/main" "refs/remotes/origin/master" "refs/heads/main" "refs/heads/master"; do
    if git rev-parse --verify -q "$ref" >/dev/null 2>&1; then
      git merge-base HEAD "$ref"
      return 0
    fi
  done
  return 1
}

contains_item() {
  local needle="$1"
  shift
  local item
  for item in "$@"; do
    if [ "$item" = "$needle" ]; then
      return 0
    fi
  done
  return 1
}

BASE_REF="$(resolve_base)" || {
  echo "ERROR: Cannot resolve guard baseline commit (set GUARD_BASE or AW_BASE)." >&2
  exit 1
}

# Build effective protected list from base commit (never solely from editable working tree).
PROTECTED=("${SHADOW_DIRS[@]}")
for p in "${CORE_PATHS[@]}"; do
  if git cat-file -e "${BASE_REF}:${p}" 2>/dev/null; then
    if ! contains_item "$p" "${PROTECTED[@]}"; then
      PROTECTED+=("$p")
    fi
  fi
done

if git cat-file -e "${BASE_REF}:${LIST}" 2>/dev/null; then
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    case "$line" in ''|'#'*) continue ;; esac
    if ! contains_item "$line" "${PROTECTED[@]}"; then
      PROTECTED+=("$line")
    fi
  done < <(git show "${BASE_REF}:${LIST}")
else
  echo "NOTICE: ${LIST} is not present on ${BASE_REF} yet (bootstrap branch); protecting existing core paths & shadow dirs." >&2
fi

CHANGED_PROTECTED=()
for p in "${PROTECTED[@]}"; do
  if ! git diff --quiet "$BASE_REF" -- "$p" 2>/dev/null || \
     [ -n "$(git ls-files --others --exclude-standard -- "$p" 2>/dev/null)" ]; then
    CHANGED_PROTECTED+=("$p")
  fi
done

if [ "${#CHANGED_PROTECTED[@]}" -gt 0 ]; then
  if [ "${GITHUB_ACTIONS:-}" = "true" ] && [ "${CI_ALLOW_PROTECTED_EDIT:-}" = "1" ]; then
    echo "NOTICE: Protected paths modified relative to ${BASE_REF}, allowed in GitHub Actions via CI_ALLOW_PROTECTED_EDIT=1:" >&2
    printf '  - %s\n' "${CHANGED_PROTECTED[@]}" >&2
  else
    echo "ERROR: Protected paths modified relative to ${BASE_REF}:" >&2
    printf '  - %s\n' "${CHANGED_PROTECTED[@]}" >&2
    echo "Revert them and fix the implementation instead. Intentional changes to protected paths require human PR review (label 'allow-protected-edit' in CI)." >&2
    exit 1
  fi
fi

# Strip ambient live secrets so offline checks stay deterministic and isolated.
unset EXA_API_KEY BEAR_EXA_API_KEYS EXA_API_KEYS \
  PARALLEL_API_KEY BEAR_PARALLEL_API_KEYS PARALLEL_API_KEYS \
  BOHR_ACCESS_KEY S2_API_KEY NCBI_API_KEY OPENALEX_API_KEY \
  BEAR_STATE_DIR

PYTHON_BIN="${PYTHON:-python3}"
export PYTHON="$PYTHON_BIN"

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/bear-check.XXXXXX")"
trap 'rm -rf "$TMP_DIR"' EXIT

export npm_config_cache="$TMP_DIR/npm-cache"
export NPM_CONFIG_CACHE="$TMP_DIR/npm-cache"

echo "[1/4] Checking shared asset parity and invariants..."
"$PYTHON_BIN" -B scripts/sync_shared.py --check

echo "[2/4] Running Python offline test suite..."
"$PYTHON_BIN" -B -m unittest discover -s tests -p 'test_*.py' -v

echo "[3/4] Packing standalone Skills archive into temp directory..."
"$PYTHON_BIN" -B scripts/pack_skills.py "$TMP_DIR/skills-dist"

echo "[4/4] Running DSH pack and Node test suite..."
npm test
