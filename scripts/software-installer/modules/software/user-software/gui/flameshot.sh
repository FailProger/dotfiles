flameshot__get_build_dependencies() {
  return 0
}

flameshot__get_runtime_dependencies() {
  return 0
}

flameshot__is_installed() {
  lib__apt_is_installed flameshot
}

flameshot__install() {
  lib__apt_install flameshot
}

flameshot__configure() {
  return 0
}

flameshot_remove() {
  lib__apt_remove flameshot
}

flameshot__deconfigure() {
  return 0
}
