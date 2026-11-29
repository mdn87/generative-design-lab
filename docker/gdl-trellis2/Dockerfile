# gdl-trellis2: TRELLIS.2-4B (RES-0021), high-quality 3D. Server profile: 48GB NVIDIA.
# See docs/gpu-compat-matrix.md for pinned facts + sources.
#
# NOTE (maturity): authored from pinned upstream facts, not yet built/run on a GPU.
# TRELLIS.2 is the real Dec-2025 release (github.com/microsoft/TRELLIS.2) — NOT the original
# microsoft/TRELLIS. Weights microsoft/TRELLIS.2-4B are MIT and not gated. gcc <= 11 for cu124 nvcc.

FROM nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04

ARG GDL_TRELLIS_REF=main
ARG TORCH_CUDA_ARCH_LIST="8.0"

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    CUDA_HOME=/usr/local/cuda-12.4 \
    TORCH_CUDA_ARCH_LIST="${TORCH_CUDA_ARCH_LIST}" \
    GDL_RUNNER=gdl-trellis2 \
    GDL_MODEL="TRELLIS.2-4B" \
    GDL_PROVIDER="microsoft" \
    GDL_MODEL_REVISION="hf:microsoft/TRELLIS.2-4B" \
    GDL_CUDA=12.4.1 \
    GDL_PYTHON=3.10 \
    HF_HOME=/vol/hf-cache \
    # Runtime env the pipeline expects (EXR HDRIs for PBR; memory behavior).
    OPENCV_IO_ENABLE_OPENEXR=1 \
    PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

# gcc-11 is required (newer gcc breaks cu124 nvcc); libjpeg-dev for pillow-simd from setup.sh --basic.
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3.10 python3.10-dev python3-pip git build-essential gcc-11 g++-11 ninja-build \
        libjpeg-dev libgl1 libglib2.0-0 libegl1 ca-certificates \
    && ln -sf /usr/bin/python3.10 /usr/bin/python \
    && ln -sf /usr/bin/python3.10-config /usr/bin/python3-config \
    && update-alternatives --install /usr/bin/gcc gcc /usr/bin/gcc-11 110 \
    && update-alternatives --install /usr/bin/g++ g++ /usr/bin/g++-11 110 \
    && rm -rf /var/lib/apt/lists/*

# Torch FIRST so the extensions build against it (all use --no-build-isolation via setup.sh).
RUN pip install --no-cache-dir -U pip setuptools wheel \
    && pip install --no-cache-dir torch==2.6.0 torchvision==0.21.0 \
        --index-url https://download.pytorch.org/whl/cu124

WORKDIR /opt
RUN git clone --recursive https://github.com/microsoft/TRELLIS.2.git trellis2 \
    && cd trellis2 && git checkout ${GDL_TRELLIS_REF} && git submodule update --init --recursive

# Run setup.sh WITHOUT --new-env (torch is already installed above) and drop the sudo apt
# (libjpeg-dev is installed in the apt layer). Full backend set for headless generation.
RUN cd /opt/trellis2 \
    && sed -i 's/sudo //g' setup.sh \
    # setup.sh only checks that nvidia-smi EXISTS to select the cuda platform; the -devel base has
    # no nvidia-smi (it comes from the runtime driver). Shim it for the build only; extensions still
    # compile via nvcc + TORCH_CUDA_ARCH_LIST. Removed after so it cannot shadow the real one.
    && mkdir -p /tmp/fakebin && printf '#!/bin/sh\nexit 0\n' > /tmp/fakebin/nvidia-smi && chmod +x /tmp/fakebin/nvidia-smi \
    && PATH="/tmp/fakebin:$PATH" bash ./setup.sh --basic --flash-attn --nvdiffrast --nvdiffrec --cumesh --o-voxel --flexgemm \
    && rm -rf /tmp/fakebin

# setup.sh does not `set -e`, so it silently swallowed failed installs: the flash-attn source
# build needs torch (build isolation hid it), and utils3d/xformers did not land. Install the
# critical pieces explicitly against the present torch, prefer xformers attention (avoids the
# heavy flash-attn source compile), then HARD-VERIFY imports so a partial image fails loudly.
ENV ATTN_BACKEND=xformers
# Constrain torch/vision on every install so an unpinned dep (xformers) cannot silently upgrade
# torch and break cu124 alignment with the compiled extensions. The guard asserts torch is intact.
RUN printf 'torch==2.6.0\ntorchvision==0.21.0\n' > /tmp/pin.txt \
    && pip install --no-cache-dir --no-build-isolation -c /tmp/pin.txt \
      "git+https://github.com/EasternJournalist/utils3d.git@9a4eb15e4021b67b12c460c7057d642626897ec8" \
    && pip install --no-cache-dir -c /tmp/pin.txt xformers \
    && (pip install --no-cache-dir --no-build-isolation -c /tmp/pin.txt flash-attn==2.7.3 \
        || echo "WARN: flash-attn not installed; using xformers backend" >&2) \
    && python -c "import torch; assert torch.__version__.startswith('2.6.0'), 'torch moved: '+torch.__version__; import xformers, utils3d, nvdiffrast; print('trellis core imports OK, torch', torch.__version__)"

COPY docker/common/emit_manifest.py /opt/emit_manifest.py
COPY docker/gdl-trellis2/run_trellis.py /opt/run_trellis.py
COPY docker/gdl-trellis2/entrypoint.sh /opt/entrypoint.sh
RUN chmod +x /opt/entrypoint.sh

VOLUME ["/vol"]
ENTRYPOINT ["/opt/entrypoint.sh"]
