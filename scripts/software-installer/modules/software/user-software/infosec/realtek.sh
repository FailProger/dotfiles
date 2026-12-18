realtek__get_build_dependencies() {
}

realtek__get_runtime_dependencies() {
}

realtek__is_installed() {
    lib__apt_is_installed linux-firmware-realtek
}

realtek__install() {
    lib__apt_install linux-firmware-realtek
}

realtek__configure() {
}

realtek__remove() {
    lib__apt_remove linux-firmware-realtek
}

realtek__deconfigure() {
}
