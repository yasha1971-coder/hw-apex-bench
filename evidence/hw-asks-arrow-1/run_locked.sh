#!/usr/bin/env bash
set -euo pipefail
# Run only once previous OVH-BENCH priority tasks have finished.
# Preadmission blocks do not consume the LOADED timed repeat budget.
root=$(pwd -P)
mkdir -p "$root/receipts"
for level in 1 3 9; do
    attempt=1
    loaded=0
    while true; do
        receipt="$root/receipts/L${level}-A${attempt}"
        if [[ -e $receipt ]]; then
            case "$(cat "$receipt/status.txt" 2>/dev/null || true)" in
                'CLEAN: '*) break;;
                'BLOCKED: '*) ((attempt+=1)); continue;;
                'LOADED: '*) ((loaded+=1)); ((attempt+=1)); ((loaded<3)) || exit 4; continue;;
                *) echo "Unresolved attempt $receipt"; exit 2;;
            esac
        fi
        set +e
        bash "$root/run-one.sh" "$level" "$attempt"
        status=$?
        set -e
        case "$status" in
            0) break;;
            3) ((attempt+=1)); sleep 30;;
            4) ((loaded+=1)); ((attempt+=1)); ((loaded<3)) || exit 4; sleep 30;;
            *) exit "$status";;
        esac
    done
done
find receipts -type f -print0 | sort -z | xargs -0 sha256sum > "$root/receipt-manifest.sha256"
sha256sum -c "$root/receipt-manifest.sha256"
