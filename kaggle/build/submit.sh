set -euo pipefail

: "${KAGGLE_API_TOKEN:?Missing GitHub secret KAGGLE_API_TOKEN}"
stage=$1
output=$2
owner=sahnouneothmane
dataset_slug="robin-build-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
dataset="$owner/$dataset_slug"
kernel="$owner/robin-kaggle-build"
dataset_dir="$RUNNER_TEMP/robin-dataset"
kernel_dir="$RUNNER_TEMP/robin-kernel"
mkdir -p "$dataset_dir" "$kernel_dir" "$output"

# The dataset is private by default. The archive is opaque to Kaggle.
tar -czf "$dataset_dir/robin-build.bin" -C "$stage" .
cat > "$dataset_dir/dataset-metadata.json" <<JSON
{"title":"$dataset_slug","id":"$dataset","licenses":[{"name":"other"}]}
JSON
kaggle datasets create -p "$dataset_dir"
deadline=$((SECONDS + 600))
while :; do
    if status=$(timeout 20s kaggle datasets status "$dataset"); then
        printf '%s\n' "$status"
        case "${status,,}" in
            *ready*) break ;;
            *error*|*failed*) exit 1 ;;
        esac
    fi
    if (( SECONDS >= deadline )); then
        echo 'Timed out waiting for the private source dataset.' >&2
        exit 1
    fi
    sleep 10
done

cp kaggle/build/run.py "$kernel_dir/"
cat > "$kernel_dir/kernel-metadata.json" <<JSON
{"id":"$kernel","title":"robin-kaggle-build","code_file":"run.py","language":"python","kernel_type":"script","is_private":true,"enable_gpu":true,"enable_internet":true,"dataset_sources":["$dataset"]}
JSON
push=$(kaggle kernels push -p "$kernel_dir" --timeout 3600)
printf '%s\n' "$push"
if [[ "$push" =~ Kernel\ version\ ([0-9]+)\ successfully\ pushed ]]; then
    kernel="$kernel/${BASH_REMATCH[1]}"
else
    echo 'Kaggle did not return a kernel version.' >&2
    exit 1
fi

deadline=$((SECONDS + 3600))
while (( SECONDS < deadline )); do
    if status=$(timeout 20s kaggle kernels status "$kernel"); then
        printf '%s\n' "$status"
        case "$status" in
            *'KernelWorkerStatus.COMPLETE'*|*'has status "COMPLETE"'*)
                if timeout 90s kaggle kernels output "$kernel" -p "$output" -o --file-pattern '^(?!.*\.log$)|^render\.log$'; then
                    if grep -Fxq "GitHub run $GITHUB_RUN_ID/$GITHUB_RUN_ATTEMPT" "$output/render.log"; then
                        exit 0
                    fi
                fi
                ;;
            *'KernelWorkerStatus.ERROR'*|*'KernelWorkerStatus.CANCEL'*|*'has status "ERROR"'*|*'has status "CANCEL'*)
                timeout 30s kaggle kernels logs "$kernel" || true
                exit 1
                ;;
        esac
    fi
    remaining=$((deadline - SECONDS))
    if (( remaining > 0 )); then
        sleep "$((remaining < 30 ? remaining : 30))"
    fi
done
echo 'Timed out waiting for the Kaggle build and its output.' >&2
exit 1
