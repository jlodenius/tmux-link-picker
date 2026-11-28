#!/bin/sh
set -eu
dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec "$dir/picker.py" bind "$dir/picker.py"
