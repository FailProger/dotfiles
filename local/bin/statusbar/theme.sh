# --- COLORS ---

# Primary colors
readonly COLOR1='#1c1c1c'
readonly COLOR2='#bc5653'
readonly COLOR3='#909d63'
readonly COLOR4='#ebc17a'
readonly COLOR5='#7eaac7'
readonly COLOR6='#aa6292'
readonly COLOR7='#70c0b1'
readonly COLOR8='#cacaca'


# --- FUNCTIONS ---

display() {
    local color_number=${2:-}
    local color

    if [ -z "$color_number" ]; then
        case "$(basename "$0")" in
            layout.sh) color_number=8 ;;
            disk.sh) color_number=3 ;;
            memory.sh) color_number=4 ;;
            microphone.sh) color_number=7 ;;
            volume.sh) color_number=5 ;;
            date.sh) color_number=8 ;;
            *) color_number=8 ;;
        esac
    fi

    case "$color_number" in
        1) color=$COLOR1 ;;
        2) color=$COLOR2 ;;
        3) color=$COLOR3 ;;
        4) color=$COLOR4 ;;
        5) color=$COLOR5 ;;
        6) color=$COLOR6 ;;
        7) color=$COLOR7 ;;
        8) color=$COLOR8 ;;
        *) color=$COLOR8 ;;
    esac

    printf "^c%s^%s^d^" "$color" "${1:-}"
}
