#!/bin/sh
# Display microphone status.

. "$(dirname "$0")/theme.sh"

if wpctl get-volume '@DEFAULT_SOURCE@' | grep -q '\[MUTED\]'; then
    display " " 2
else
    display ""
fi
