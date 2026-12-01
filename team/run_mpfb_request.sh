set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
pin=d9648f3257a0b9712281d466245f30d656250154
curl --retry 3 -fsSL "https://codeload.github.com/makehumancommunity/mpfb2/zip/$pin" -o "$work/mpfb.zip"
unzip -q "$work/mpfb.zip" -d "$work"
curl --retry 3 -fsSL https://download.blender.org/release/Blender4.3/blender-4.3.2-linux-x64.tar.xz -o "$work/blender.tar.xz"
tar -xJf "$work/blender.tar.xz" -C "$work"
pack_url=files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip
curl --retry 3 -fsSL "https://$pack_url" -o "$work/system_assets.zip" || curl --retry 3 -fsSL "https://files2.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip" -o "$work/system_assets.zip"
curl --retry 3 -fsSL "https://files.makehumancommunity.org/functional/haireditor.zip" -o "$work/haireditor.zip" || curl --retry 3 -fsSL "https://files2.makehumancommunity.org/functional/haireditor.zip" -o "$work/haireditor.zip" || true
export ROBIN_HAIR_PACK="$work/haireditor.zip" ROBIN_ASSET_PACK="$work/system_assets.zip" MPFB_SOURCE="$work/mpfb2-$pin/src/mpfb" ROBIN_PLAN="$1" ROBIN_OUT="$2" BLENDER_USER_RESOURCES="$work/config"
xvfb-run -a "$work/blender-4.3.2-linux-x64/blender" -b -Y -t 2 --python-exit-code 1 --python team/build_mpfb_request.py

if [[ "${ROBIN_JOIN_HALTER:-false}" == true ]]; then
    xvfb-run -a "$work/blender-4.3.2-linux-x64/blender" -b "$ROBIN_OUT/robin_full.blend" -Y -t 2 --python-exit-code 1 --python team/assemble_robin_halter.py -- dress-delivery/robin_halter_dress_latest.blend "$ROBIN_OUT/assembly/robin_full_with_dress.blend"
fi
