# Conda Environment Setup

```bash
# 0. Environment name (change as desired)
export ENV_NAME="VE"

# 1. Create & activate env (recent JAX versions need Python 3.12 or later)
conda create --name $ENV_NAME python=3.12 -y
conda activate $ENV_NAME

# 2. conda-forge (strict priority) + core scientific packages & debugger
conda config --add channels conda-forge
conda config --set channel_priority strict
conda install numpy scipy astropy cython h5py matplotlib pandas pytest iminuit ipdb ipympl -y

# 3. Jupyter + register env as a kernel (for VS Code / JupyterLab)
pip install notebook jupyterlab ipykernel
python -m ipykernel install --user --name=$ENV_NAME --display-name "Python ($ENV_NAME)"

# 4. JAX with GPU: cuda13 needs NVIDIA driver 580 or later (check with `nvidia-smi`),
#    cuda12 is for older drivers
pip install -U "jax[cuda13]"

# 5. Paul Tol colorblind-safe palettes
pip install tol-colors
```
---
## Step 3: Install Optional Packages

### Option 1: Install PyTorch
PyTorch is a popular deep learning framework, but it is optional if you are not working on machine learning projects.
```bash
# With GPU: choose the index for your driver at https://pytorch.org/get-started/locally/
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu132

# Without GPU
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```
PyTorch no longer publishes conda packages in its `pytorch` channel. The `pip` packages include their own CUDA libraries, so they only need the NVIDIA driver.
---
### Option 2: Install BACCO
**BACCO** is a library for cosmological emulators, useful in research for fast interpolation of theoretical predictions.
```bash
# Clone the BACCO repository and install it in editable mode
git clone https://bitbucket.org/rangulo/baccogit.git
cd ./baccogit
pip install -e .
```
**Optional: Install CLASS**
Some BACCO functionalities require the **CLASS** cosmology code for Boltzmann equation solutions.
```bash
# Navigate to the directory where you want to install CLASS
cd /lscratch/your_user/programs

# Clone the CLASS repository
git clone https://github.com/lesgourg/class_public.git class

# Compile CLASS
cd class
make
```
### Explanation of BACCO and CLASS
- **BACCO**: Provides tools for emulating cosmological data, making it faster to obtain predictions compared to running full simulations.
- **CLASS**: A Boltzmann solver used in cosmology to compute power spectra and other theoretical predictions.
---
## Step 4: Verify the Environment
Run the following script to check different libs and packages: [[validate_environment.py]]

---
## Step 5: Save and Share the Environment
```bash
# Export the environment to a YAML file
conda env export > VE.yml                  # exact copy, for the same system
conda env export --from-history > VE.yml   # only what you asked conda for (no pip packages)

# Recreate the environment later or on another machine
conda env create -f VE.yml
```
