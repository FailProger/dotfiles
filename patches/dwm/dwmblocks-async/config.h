#ifndef CONFIG_H
#define CONFIG_H

// String used to delimit block outputs in the status.
#define DELIMITER "  "

// Maximum number of Unicode characters that a block can output.
#define MAX_BLOCK_OUTPUT_LENGTH 128

// Control whether blocks are clickable.
#define CLICKABLE_BLOCKS 0

// Control whether a leading delimiter should be prepended to the status.
#define LEADING_DELIMITER 0

// Control whether a trailing delimiter should be appended to the status.
#define TRAILING_DELIMITER 0

// Define blocks for the status feed as X(icon, cmd, interval, signal).
#define BLOCKS(X) \
	X("", "$HOME/.local/bin/statusbar/layout.sh", 0, 1) \
	X("", "$HOME/.local/bin/statusbar/disk.sh", 1800, 0) \
	X("", "$HOME/.local/bin/statusbar/memory.sh", 5, 0) \
	X("", "$HOME/.local/bin/statusbar/microphone.sh", 0, 2) \
	X("", "$HOME/.local/bin/statusbar/volume.sh", 0, 3) \
	X("", "$HOME/.local/bin/statusbar/date.sh", 1, 0) \

#endif // CONFIG_H
