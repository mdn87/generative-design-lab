# gdl-ltx25: LTX video via ComfyUI (RES-0012 + RES-0011/0013). Server profile: A100 80GB / H100.
# See docs/gpu-compat-matrix.md for pinned facts + sources.
#
# NOTE (maturity): authored from pinned upstream facts, not yet built/run on a GPU.
# CUDA floor is 12.8 (q8 kernels), NOT 12.7. Weights are gated (HF_TOKEN) and live on the volume.
# Version tension: the ComfyUI-LTXVideo node documents LTX-2.3 (Track A, pinned here); LTX-2.5 via
# ComfyUI core is an optional overlay. Video only — excluded from the 3D benchmark (EXP-0017).

FROM nvidia/cuda:12.8.1-cudnn-devel-ubuntu22.04

ARG GDL_COMFY_REF=master
ARG GDL_LTXNODE_REF=master
ARG TORCH_CUDA_ARCH_LIST="8.0;9.0"

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    CUDA_HOME=/usr/local/cuda \
    TORCH_CUDA_ARCH_LIST="${TORCH_CUDA_ARCH_LIST}" \
    GDL_RUNNER=gdl-ltx25 \
    GDL_MODEL="LTX-Video" \
    GDL_PROVIDER="lightricks" \
    GDL_MODEL_REVISION="hf:Lightricks/LTX-2.3" \
    GDL_SOURCE_SYSTEM=comfyui \
    GDL_CUDA=12.8.1 \
    GDL_PYTHON=3.12 \
    HF_HOME=/vol/hf-cache \
    OPENCV_IO_ENABLE_OPENEXR=1

# Python 3.12 (safer than 3.13 for compiled kernels). -devel base for q8_kernels/sageattention nvcc.
RUN apt-get update && apt-get install -y --no-install-recommends \
        software-properties-common ca-certificates git wget \
    && add-apt-repository -y ppa:deadsnakes/ppa && apt-get update \
    && apt-get install -y --no-install-recommends \
        python3.12 python3.12-dev python3.12-venv build-essential ninja-build \
        ffmpeg libgl1 libglib2.0-0 \
    && ln -sf /usr/bin/python3.12 /usr/bin/python \
    && ln -sf /usr/bin/python3.12-config /usr/bin/python3-config \
    && wget -q https://bootstrap.pypa.io/get-pip.py -O /tmp/get-pip.py && python /tmp/get-pip.py \
    && rm -rf /var/lib/apt/lists/* /tmp/get-pip.py

# Torch FIRST from the cu128 index so ComfyUI's unpinned torch line can't drag a mismatched build.
RUN pip install --no-cache-dir -U pip setuptools wheel packaging ninja \
    && pip install --no-cache-dir torch==2.7.* torchvision torchaudio \
        --index-url https://download.pytorch.org/whl/cu128

# Pin the resolved torch as a global constraint so no later unpinned dep (ComfyUI, LTX node,
# q8 kernels) can silently move it off cu128 (the TRELLIS xformers->cu130 clobber lesson).
RUN V=$(python -c "import torch;print(torch.__version__.split('+')[0])") \
    && printf 'torch==%s\n' "$V" > /opt/pin.txt && cat /opt/pin.txt
ENV PIP_CONSTRAINT=/opt/pin.txt

WORKDIR /opt
RUN git clone https://github.com/comfyanonymous/ComfyUI.git comfyui \
    && cd comfyui && git checkout ${GDL_COMFY_REF} \
    && pip install --no-cache-dir -r requirements.txt

RUN cd /opt/comfyui/custom_nodes \
    && git clone https://github.com/Lightricks/ComfyUI-LTXVideo.git \
    && cd ComfyUI-LTXVideo && git checkout ${GDL_LTXNODE_REF} \
    # Pin the unpinned node deps for reproducibility.
    && pip install --no-cache-dir -r requirements.txt "transformers==4.50.3" "diffusers==0.31.0"

# Optional int8 path (24GB fit): q8 kernels require CUDA >= 12.8 and no build isolation.
RUN pip install --no-cache-dir --no-build-isolation \
        git+https://github.com/Lightricks/LTX-Video-Q8-Kernels.git || \
    echo "WARN: q8_kernels build skipped; bf16 path still works on 80GB." >&2

# Fail loudly if any install moved torch off the pinned cu128 line.
RUN python -c "import torch; assert torch.__version__.startswith('2.7'), 'torch moved: '+torch.__version__; print('ltx torch intact', torch.__version__)"

COPY docker/common/emit_manifest.py /opt/emit_manifest.py
COPY docker/gdl-ltx25/entrypoint.sh /opt/entrypoint.sh
RUN chmod +x /opt/entrypoint.sh

# ComfyUI models/ (checkpoints, text_encoders, upscalers) map to the network volume.
EXPOSE 8188
VOLUME ["/vol"]
ENTRYPOINT ["/opt/entrypoint.sh"]
