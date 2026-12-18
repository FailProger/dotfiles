#!/bin/sh
# Display disk usage for `/`.

readonly TARGET='/'

used=$(df --output=used -h "$TARGET" 2>/dev/null | tail -n 1 | xargs)

percent_used=$(df --output=pcent "$TARGET" 2>/dev/null | tail -n 1 | grep -o '[[:digit:]]\+')
[ "$percent_used" -ge 90 ] && color=2

. "$(dirname "$0")/theme.sh"
display "󰋊 ${used}iB" "${color:-}"
