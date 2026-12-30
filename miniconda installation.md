# Miniconda

[Miniconda](https://docs.conda.io/projects/miniconda/en/latest/) installs `conda`, which manages Python versions, packages and separate environments. It does not need `sudo`.

```bash
wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh -O /tmp/miniconda.sh
bash /tmp/miniconda.sh -b -p ~/.miniconda3
rm /tmp/miniconda.sh

# Use the community channel, and do not mix it with others
~/.miniconda3/bin/conda config --add channels conda-forge
~/.miniconda3/bin/conda config --set channel_priority strict
```

Then run `scripts/install.sh` and open a new terminal. The configuration finds conda in `~/.miniconda3` or `~/miniconda3`; for another place, set `CONDA_ROOT` in `~/.config/shell/local.sh`.

If you do not use the configuration of this repository, run `~/.miniconda3/bin/conda init zsh` (or `bash`) instead.

## Good habits

- Do not install packages in `base`. Create one environment per project: [[Setup Python Virtual Environments]].
- Free the space of old downloads from time to time: `conda clean --all`.
- See the size of each environment: `du -sh ~/.miniconda3/envs/*`.
