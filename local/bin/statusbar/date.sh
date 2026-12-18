#!/bin/sh
# Display the current time in HH:MM:SS.

. "$(dirname "$0")/theme.sh"
display "󰥔 $(date '+%H:%M:%S' 2>/dev/null) "
