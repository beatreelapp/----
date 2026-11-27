# Prebuilt Blender image for Robin chat renders (pulled on demand instead of rebuilding for 5 minutes).
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl xz-utils xvfb xauth libgl1 libgl1-mesa-dri libxi6 libxrender1 libxfixes3 libxkbcommon0 libsm6 libxss1 libxxf86vm1 libgomp1 libpulse0 libegl1 && rm -rf /var/lib/apt/lists/*
RUN mkdir /opt/blender && curl --retry 3 -fsSL https://download.blender.org/release/Blender4.3/blender-4.3.2-linux-x64.tar.xz | tar -xJ --strip-components=1 -C /opt/blender && /opt/blender/blender --version
