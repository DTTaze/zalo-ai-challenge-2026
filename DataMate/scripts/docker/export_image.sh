#!/usr/bin/env bash
set -euo pipefail

tag="zaic2026_datamate_makeptitgreatagain:final"
name="zaic2026_datamate_makeptitgreatagain.tar.gz"
output_dir="${1:-.}"
mkdir -p "$output_dir"
output_dir="$(cd "$output_dir" && pwd)"
archive="$output_dir/$name"

docker save "$tag" | gzip -1 > "$archive"
uncompressed_bytes="$(gzip -dc "$archive" | wc -c | tr -d '[:space:]')"
if (( uncompressed_bytes > 100000000000 )); then
  echo "Uncompressed archive exceeds 100 GB: $uncompressed_bytes bytes" >&2
  exit 1
fi
(
  cd "$output_dir"
  md5sum "$name" > "$name.md5"
  md5sum -c "$name.md5"
)
printf 'Archive: %s\nUncompressed bytes: %s\nMD5: %s\n' \
  "$archive" "$uncompressed_bytes" "$archive.md5"
