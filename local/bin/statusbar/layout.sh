#!/bin/sh
# Display the active keyboard layout.
#
# Start in backgroun and get signal offset:
#    ~/.local/bin/statusbar/layout.sh watch 1

readonly SCRIPT_DIR=$(dirname "$0")

case "${1:-}" in
    watch)
        signal_offset=${2:-1}
        signal_number=$((34 + signal_offset))
        exec "$SCRIPT_DIR/lib/xkbgroup" --watch \
            "pkill -${signal_number} -x dwmblocks"
        ;;
esac

. "$SCRIPT_DIR/theme.sh"
display " 󰌌 $("$SCRIPT_DIR/lib/xkbgroup" 2>/dev/null)"
