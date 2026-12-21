#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Enrico Weigelt, metux IT consult <info@metux.net>

set -eu

os=$1
builder_version=$2
release=$3
context=$4
data_dir="${VM_IMAGE_DATA_DIR:-$RUNNER_TEMP/vmactions-data}"
cache_dir="${VM_IMAGE_CACHE_DIR:-$RUNNER_TEMP/vmactions-cache}"
image_rel="$os/v$builder_version/$os-$release.qcow2"
src="$data_dir/$image_rel"

# A prepared-cache hit boots directly from cache-dir; a cache miss writes the
# prepared disk to data-dir. Prefer the latter, then fall back to the former.
if [ ! -s "$src" ]; then
    src="$cache_dir/$image_rel"
fi

if [ ! -s "$src" ]; then
    matches=$(find "$data_dir" "$cache_dir" -type f -name '*.qcow2' -print)
    set -- $matches
    if [ "$#" -ne 1 ]; then
        echo "Expected one qcow2 under $data_dir or $cache_dir, found $#:" >&2
        printf '%s\n' "$matches" >&2
        exit 1
    fi
    src=$1
fi

test -s "$src"
# vmactions leaves its verification VM running; never export a live qcow2.
sh ./.github/scripts/vm-image/stop-qemu.sh
# Re-encode the guest disk to rebuild qcow2 metadata instead of modifying the source in place.
mkdir -p "$context"
tmp="$context/vm-image.qcow2.tmp"
qemu-img convert -p -f qcow2 -O qcow2 "$src" "$tmp"
qemu-img check "$tmp"
mv "$tmp" "$context/vm-image.qcow2"
sha256sum "$context/vm-image.qcow2" | cut -d' ' -f1 > "$context/vm-image.qcow2.sha256"
