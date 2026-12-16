# Shared by the local Linux test runners. Callers must unmount after removing containers.
compile_binder_probe() {
    cc -static -O2 -Wall -Werror -o "$1" "$(dirname "${BASH_SOURCE[0]}")/binder.c"
}

prepare_binder() {
    local dir=$1 helper=$2 name node major minor
    local -n options=$3
    options=()
    mount -t binder binder "$dir"
    (cd "$dir" && "$helper" create)
    for name in binder hwbinder vndbinder; do
        node=$dir/$name
        [[ -c $node ]]
        major=$((16#$(stat -c '%t' "$node")))
        minor=$((16#$(stat -c '%T' "$node")))
        options+=(--mount "type=bind,src=$node,dst=/dev/$name" --device-cgroup-rule "c $major:$minor rw")
    done
}
