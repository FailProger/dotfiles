lib__git_get_latest_release_tag() {
  local repo="${1:?'Do not get repo!'}"

  git ls-remote --tags --refs --sort=-v:refname "$repo" 2> /dev/null \
    | awk -F '\t' '{ sub(/^refs\/tags\//, "", $2); print $2 }' \
    | grep -E '^v[0-9]+(\.[0-9]+)*$' \
    | head -n 1
}
