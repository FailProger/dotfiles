#!/bin/sh
# Display volume levels.
#
# To switch target use:
#    volume.sh set-target [SYS, MUS, DAW, VOI]

# Configuration
readonly DEVICE='Topping_E2x2_OTG'
readonly STEP='5%'

# Constants
readonly STATE_DIR="${XDG_RUNTIME_DIR:-$HOME/.local/state}/statusbar"
readonly STATE="$STATE_DIR/volume-target"
readonly ORDER='SYS MUS DAW VOI'

if wpctl inspect '@DEFAULT_SINK@' | grep -q "$DEVICE"; then
    target=$(cat "$STATE" 2>/dev/null)

    case "$target" in
        SYS) target_suffix='_0_0_1__sink' ;;
        MUS) target_suffix='_0_2_3__sink' ;;
        DAW) target_suffix='_0_4_5__sink' ;;
        VOI) target_suffix='_0_6_7__sink' ;;
        *)
            target='SYS'
            target_suffix='_0_0_1__sink'
            ;;
    esac

    id=$(
        pactl list sinks | awk -v RS='' -v s="$target_suffix" '
            index($0, s) && match($0, /object\.id = "[^"]*"/) {
                s = substr($0, RSTART, RLENGTH)
                split(s, a, "\"")
                print a[2]
                exit
            }'
    )
else
    id='@DEFAULT_SINK@'
fi

case "${1:-}" in
    set-target)
        if [ -z "$target" ]; then exit 1; fi
        mkdir -p "$STATE_DIR"; printf '%s\n' "${2:-}" > "$STATE"
        exit 0
        ;;
    up)
        wpctl set-volume --limit=1.0 "$id" "$STEP+"
        exit 0
        ;;
    down)
        wpctl set-volume --limit=1.0 "$id" "$STEP-"
        exit 0
        ;;
    mute)
        wpctl set-mute "$id" toggle
        exit 0
        ;;
esac

value=$(wpctl get-volume "$id" 2>/dev/null)

. "$(dirname "$0")/theme.sh"

if printf '%s\n' "$value" | grep -q '\[MUTED\]'; then
    display " " 2
else
    volume=$(printf "%s\n" "$value" | awk '{printf "%d", $2 * 100}')

    if [ "$volume" -gt 49 ]; then
        icon=""
    elif [ "$volume" -gt 24 ]; then
        icon=""
    else
        icon=""
    fi

    display "${icon} ${volume}%"
fi

if [ -n "$target" ]; then
    for t in $ORDER; do
        printf " "
        if [ "$t" = "$target" ]; then
            display "[" 7
            display "$t" 8
            display "]" 7
        else
            display "$t"
        fi
    done
fi
