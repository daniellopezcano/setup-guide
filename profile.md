# `.profile`

Read once **at login** by bash, `sh` and the graphical session; zsh does not read it. See [[Handling Login and Non-Login Shells]].

The file is [`dotfiles/profile`](dotfiles/profile), and `scripts/install.sh` links it to `~/.profile`. It only loads the environment variables and, in bash, `.bashrc`.

The graphical session reads it with `sh`, so it must:

- use only POSIX syntax: `[ ... ]` and `.`, not `[[ ... ]]` and `source`;
- never run `exec zsh`, which would replace the session that is starting;
- print nothing.

## Example: a cluster with modules

On a cluster, the modules go in `~/.config/shell/local.sh`. If several clusters share the same home directory, separate them by host name:

```bash
case "$(hostname)" in
    myserver*)
        module purge
        module load OpenMPI/4.0.3-GCC-9.3.0
        module load FFTW/3.3.8-gompi-2020a
        module load GSL/2.6-GCC-9.3.0
        module load HDF5/1.10.6-gompi-2020a
        module load CMake/.3.16.4-GCCcore-9.3.0
        module load OpenBLAS/0.3.9-GCC-9.3.0
        export JUPYTER_CONFIG_DIR=/lscratch/your_user/programs/.jupyter
        export JUPYTER_DATA_DIR=/lscratch/your_user/programs/.jupyter
        ;;
    *)
        module purge
        module load OpenMPI/2.1.1-GCC-6.4.0-2.28   # mpicc and the MPI functions
        module load GSL/2.4-GCCcore-6.4.0
        module load HDF5/1.10.1-foss-2017b         # also loads FFTW3
        module load Python/2.7.14-foss-2017b
        ;;
esac
export SYSTYPE=DIPC
```

`module` must exist when this file is read. If it does not in `ssh host command`, put the block at the end of `~/.bashrc` or `~/.zshrc` instead.
