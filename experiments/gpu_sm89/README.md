# SM89 native GPU experiment

Pure Qi generates an ELF64 CUDA executable (CUBIN) in memory, loads it through the Windows NVIDIA driver, and executes scalar and parallel vector unsigned 32-bit addition with wraparound. No PTX, CUDA toolkit, external assembler, input binary, or Python runtime is used by the experiment.

```sh
qi check experiments/gpu_sm89
qi build -o build/gpu_sm89.exe experiments/gpu_sm89
./build/gpu_sm89.exe
```

Requires Windows x64, `nvcuda.dll`, and an SM89 GPU at device ordinal zero. Tested on RTX 4050 Laptop, driver 591.74. The executable checks the device architecture before loading code. Two scalar register encodings and five input cases each are checked, including overflow. Vector tests cover lengths 1, 31, 32, 127, 128, 129, 1025 and 65537 with 128 threads per block, every output checked and 128 trailing guard words verified.

`cubin.qi` implements a deliberately tiny instruction encoder and single-kernel container writer. `main_windows.qi` handles the CUDA driver ABI and scalar tests. `vector.qi` emits the vector kernel; `vector_windows.qi` allocates buffers and verifies results. S2R and LDG use explicit write-scoreboard barriers; the following consumers wait conservatively. The CUDA ELF metadata and instruction fields were investigated using nvdisasm-re (https://github.com/edmcman/nvdisasm-re, revision 8caf50c6c57616d6a4f068e2420944af524db149) as a reference. No dependency on that project at build or run time.

Experimental only: fixed SM89 scheduling, two fixed parameter layouts, fixed 128-thread vector blocks, no general assembler, no language or standard-library API. Driver errors abort the process; not a production resource-management API. Not part of default tests, which must remain GPU-independent.
