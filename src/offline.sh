#!/usr/bin/env bash
# Called by the trusted workflow with a private runner temporary directory.
set -euo pipefail
base="${1:?missing runner temp directory}"
# Fetch only pinned Tesseract data, never with source content or credentials.
for lang in eng chi_sim; do
    file="$base/wheels/$lang.traineddata"
    if [[ ! -f "$file" ]]; then
        curl --fail --silent --show-error --retry 2 --max-time 60 \
          "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/$lang.traineddata" -o "$file"
    fi
done
(
    cd "$base/wheels"
    echo "a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730  chi_sim.traineddata" | sha256sum --check
    echo "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2  eng.traineddata" | sha256sum --check
)
mkdir "$base/out" "$base/previous"
if [[ -f knowledge/MANIFEST.json ]]; then
    cp knowledge/MANIFEST.json "$base/previous/"
fi
docker run --rm --network none --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  --user "$(id -u):$(id -g)" --pids-limit 96 --memory 5g --cpus 2 --ulimit fsize=536870912:536870912 \
  --tmpfs /tmp:rw,exec,nosuid,nodev,size=2g -w /app \
  -v "$PWD/src:/app/src:ro" -v "$PWD/config:/app/config:ro" -v "$PWD/tests:/app/tests:ro" \
  -v "$PWD/requirements.txt:/app/requirements.txt:ro" \
  -v "$base/wheels:/wheels:ro" -v "$base/snapshot:/snapshot:ro" -v "$base/previous:/previous:ro" -v "$base/out:/out:rw" \
  python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 \
  sh -ec '
    export PYTHONDONTWRITEBYTECODE=1 HOME=/tmp OMP_THREAD_LIMIT=1 RAYON_NUM_THREADS=1
    python -m pip install --no-cache-dir --disable-pip-version-check --no-index --find-links=/wheels --require-hashes --only-binary=:all: --target=/tmp/lib -r requirements.txt -q
    export PYTHONPATH=/tmp/lib
    python -m unittest -v tests.test_acquire tests.test_extract tests.test_build
    # Keep all parser diagnostics off public Actions logs.
    python -m src.build >/tmp/build.log 2>&1 || {
      echo "Extraction or quality gate failed. Reproduce in a trusted environment to review details." >&2
      exit 1
    }
  '
