# Settings for one machine only. scripts/install.sh copies this file to
# ~/.config/shell/local.sh, which is not in the repository. Uncomment what you need.
# Plain POSIX sh, no output: every shell reads it.

# CUDA toolkit (only needed to compile CUDA code; see the CUDA guide).
# path_prepend /usr/local/cuda-12.8/bin
# export LD_LIBRARY_PATH="/usr/local/cuda-12.8/lib64"

# Temporary files on the /home disk, for machines with a small root partition.
# export TMPDIR="$HOME/tmp/pip-tmp"
# export PIP_CACHE_DIR="$HOME/tmp/pip-cache"
# [ -d "$TMPDIR" ] || mkdir -p "$TMPDIR"

# Conda, if it is not in ~/.miniconda3 or ~/miniconda3.
# export CONDA_ROOT="/lscratch/$USER/miniconda3"
