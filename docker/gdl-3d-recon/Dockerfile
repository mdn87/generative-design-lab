# gdl-3d-recon: SPAR3D (RES-0029) + TripoSR (RES-0022) reconstruction baseline lane.
# Server profile: 24GB NVIDIA. See docs/gpu-compat-matrix.md for pinned facts + sources.
#
# NOTE (maturity): authored from pinned upstream facts, not yet built/run on a GPU.
# Pin GDL_SPAR3D_REF / GDL_TRIPOSR_REF to a commit SHA before a production build.
# A -devel base image is required: both models compile CUDA/C++ extensions.

FROM nvidia/cuda:12.1.1-cudnn8-devel-ubuntu22.04

ARG GDL_SPAR3D_REF=main
ARG GDL_TRIPOSR_REF=main
ARG TORCH_CUDA_ARCH_LIST="8.6"

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    CUDA_HOME=/usr/local/cuda \
    # Match the rented card: 8.0 A100, 8.6 A5000/A6000, 8.9 L40/4090. Override at build.
    TORCH_CUDA_ARCH_LIST="${TORCH_CUDA_ARCH_LIST}" \
    GDL_RUNNER=gdl-3d-recon \
    GDL_CUDA=12.1.1 \
    GDL_PYTHON=3.10

# System deps: python 3.10, git (for git+ deps), C++17 toolchain (torchmcubes/uv_unwrapper),
# GL/EGL + ffmpeg (TripoSR imageio/moderngl/rembg).
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3.10 python3.10-dev python3-pip git build-essential ninja-build \
        ffmpeg libgl1 libegl1 libglib2.0-0 wget ca-certificates \
    && ln -sf /usr/bin/python3.10 /usr/bin/python \
    && rm -rf /var/lib/apt/lists/*

# Install PyTorch FIRST (both repos leave it unpinned and require a CUDA-matched build).
RUN pip install --no-cache-dir -U pip setuptools==69.5.1 wheel \
    && pip install --no-cache-dir torch==2.5.1 torchvision==0.20.1 \
        --index-url https://download.pytorch.org/whl/cu121

WORKDIR /opt

# --- SPAR3D --------------------------------------------------------------------------
# Compiles texture_baker (CUDA) + uv_unwrapper (C++17); pulls CLIP/AlphaCLIP via git.
# --no-build-isolation: reuse the image's torch (for the CUDA/C++ extensions) and pinned
# setuptools 69.5.1 (AlphaCLIP's setup.py imports pkg_resources, removed in setuptools 81).
# Weights are gated: mount HF_TOKEN at runtime and accept the Stability Community License.
RUN git clone https://github.com/Stability-AI/stable-point-aware-3d.git spar3d \
    && cd spar3d && git checkout ${GDL_SPAR3D_REF} \
    # texture_baker's setup.py builds CPU-only unless a GPU is visible at build time OR USE_CUDA=1.
    # docker build has no GPU, so force it, else torch.ops.texture_baker_cpp.rasterize is missing
    # for the CUDA backend at runtime (NotImplementedError). CUDA_HOME + arch list are already set.
    && USE_CUDA=1 pip install --no-cache-dir --no-build-isolation -r requirements.txt \
    # transparent_background imports a GUI (flet) at top level; newer flet dropped
    # FilePickerResultEvent. Pin a compatible flet so the headless import works.
    && pip install --no-cache-dir "flet==0.21.2" \
    # requirements-remesh (gpytoolbox, pynanoinstantmeshes) is "optional" but run.py reads
    # args.reduction_count_type unconditionally while only registering that arg when these are
    # present -> AttributeError crash without them. Install so the mesh export path works.
    && pip install --no-cache-dir -r requirements-remesh.txt

# --- TripoSR -------------------------------------------------------------------------
# torchmcubes must recompile WITH CUDA visible, so it needs the installed torch at build
# time (--no-build-isolation). Under no-isolation its build backend must be pre-installed:
# torchmcubes builds with scikit-build-core + cmake (pybind11/ninja for the CUDA extension).
# onnxruntime: newer rembg no longer pulls it automatically but imports it at load.
RUN pip install --no-cache-dir scikit-build-core cmake ninja pybind11 onnxruntime \
    && git clone https://github.com/VAST-AI-Research/TripoSR.git triposr \
    && cd triposr && git checkout ${GDL_TRIPOSR_REF} \
    && pip install --no-cache-dir --no-build-isolation -r requirements.txt \
    && pip uninstall -y torchmcubes \
    && pip install --no-cache-dir --no-build-isolation git+https://github.com/tatsy/torchmcubes.git

COPY docker/common/emit_manifest.py /opt/emit_manifest.py
COPY docker/gdl-3d-recon/entrypoint.sh /opt/entrypoint.sh
RUN chmod +x /opt/entrypoint.sh

# Weights and outputs live on the mounted network volume, not in the image.
ENV HF_HOME=/vol/hf-cache
VOLUME ["/vol"]
ENTRYPOINT ["/opt/entrypoint.sh"]
