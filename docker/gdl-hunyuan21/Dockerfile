# gdl-hunyuan21: Hunyuan3D 2.1 (RES-0020), high-quality 3D. Server profile: 48GB NVIDIA.
# See docs/gpu-compat-matrix.md for pinned facts + sources.
#
# NOTE (maturity): build-verified locally, not yet generation-verified (needs 48GB GPU + weights).
# LICENSE REGION TRAP: the Tencent Community License grants no rights in the EU, UK, or
# South Korea — rent the GPU in a non-excluded region. Weights may be gated (HF_TOKEN).
#
# Python 3.11 (not the base's 3.10): Hunyuan's texture stage requires bpy (Blender-as-a-module)
# for convert_obj_to_glb, and bpy only ships a Linux wheel for Python 3.11.

FROM nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04

ARG GDL_HUNYUAN_REF=main
ARG TORCH_CUDA_ARCH_LIST="8.0"

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    CUDA_HOME=/usr/local/cuda \
    # 8.0 A100, 8.6 A6000, 8.9 L40S/4090, 9.0 H100. Override to match the rented card.
    TORCH_CUDA_ARCH_LIST="${TORCH_CUDA_ARCH_LIST}" \
    GDL_RUNNER=gdl-hunyuan21 \
    GDL_MODEL="Hunyuan3D-2.1" \
    GDL_PROVIDER="tencent" \
    GDL_MODEL_REVISION="hf:tencent/Hunyuan3D-2.1" \
    GDL_CUDA=12.4.1 \
    GDL_PYTHON=3.11 \
    HF_HOME=/vol/hf-cache

# Python 3.11 from deadsnakes (ubuntu22.04 ships 3.10); get-pip since deadsnakes has no pip.
RUN apt-get update && apt-get install -y --no-install-recommends \
        software-properties-common ca-certificates git wget build-essential ninja-build \
        libgl1 libglib2.0-0 libegl1 libxrender1 \
    && add-apt-repository -y ppa:deadsnakes/ppa && apt-get update \
    && apt-get install -y --no-install-recommends python3.11 python3.11-dev python3.11-venv \
    && ln -sf /usr/bin/python3.11 /usr/bin/python \
    # compile_mesh_painter.sh calls python3-config; ship the 3.11 one under that name.
    && ln -sf /usr/bin/python3.11-config /usr/bin/python3-config \
    && wget -q https://bootstrap.pypa.io/get-pip.py -O /tmp/get-pip.py && python /tmp/get-pip.py \
    && rm -rf /var/lib/apt/lists/* /tmp/get-pip.py

RUN pip install --no-cache-dir -U pip setuptools wheel \
    && pip install --no-cache-dir torch==2.5.1 torchvision==0.20.1 torchaudio==2.5.1 \
        --index-url https://download.pytorch.org/whl/cu124

WORKDIR /opt
RUN git clone https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1.git hunyuan3d \
    && cd hunyuan3d && git checkout ${GDL_HUNYUAN_REF} \
    # Strip Tencent/Aliyun mirror --extra-index-url lines for a reproducible build, and Hunyuan's
    # exact bpy==4.0 pin (no Linux wheel); a 3.11-compatible bpy is installed explicitly below.
    && sed -i '/extra-index-url/d;/^bpy==/d' requirements.txt \
    # blinker 1.4 leaks in from the system (software-properties-common) as a distutils install pip
    # cannot upgrade; ignore it so gradio's newer blinker installs without a failed uninstall.
    && pip install --no-cache-dir --ignore-installed blinker \
    && pip install --no-cache-dir -r requirements.txt

# Custom CUDA extension + C++ mesh painter (the two build failure points).
# Verify the custom_rasterizer path on the pinned commit (some mirrors nest it under packages/).
RUN cd /opt/hunyuan3d/hy3dpaint/custom_rasterizer && pip install --no-cache-dir --no-build-isolation -e . \
    && cd /opt/hunyuan3d/hy3dpaint/DifferentiableRenderer && bash compile_mesh_painter.sh \
    # Fail loudly rather than silently ship without the mesh-painter extension.
    && ls -1 *.so

# Required by the paint pipeline.
RUN mkdir -p /opt/hunyuan3d/hy3dpaint/ckpt \
    && wget -q https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth \
        -P /opt/hunyuan3d/hy3dpaint/ckpt

# bpy (Blender) dynamically links X11/GL shared libs even when run headless. Install them or
# `import bpy` fails with e.g. libXi.so.6 not found.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libx11-6 libxi6 libxxf86vm1 libxfixes3 libxkbcommon0 libglu1-mesa \
        libsm6 libice6 libxrandr2 libxinerama1 libxcursor1 \
    && rm -rf /var/lib/apt/lists/*

# bpy is a hard top-level import in the texture path (mesh_utils.convert_obj_to_glb). Install the
# Python 3.11 Linux wheel, then verify the whole paint import chain (bpy + mesh painter) resolves
# so a bpy API mismatch fails the build instead of shipping a broken texture stage.
RUN pip install --no-cache-dir bpy \
    && cd /opt/hunyuan3d \
    && python -c "import sys; sys.path.insert(0,'hy3dpaint'); sys.path.insert(0,'hy3dshape'); from DifferentiableRenderer.mesh_utils import convert_obj_to_glb; import bpy; print('hunyuan paint import OK: bpy', bpy.app.version_string)"

COPY docker/common/emit_manifest.py /opt/emit_manifest.py
COPY docker/gdl-hunyuan21/run_hunyuan.py /opt/run_hunyuan.py
COPY docker/gdl-hunyuan21/entrypoint.sh /opt/entrypoint.sh
RUN chmod +x /opt/entrypoint.sh

VOLUME ["/vol"]
ENTRYPOINT ["/opt/entrypoint.sh"]
