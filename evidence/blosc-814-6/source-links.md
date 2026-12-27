# Why applications use one decoder thread per reader

The context of this comparison is [Blosc #814](https://github.com/Blosc/c-blosc2/issues/814) and [the maintainer's request for evidence on the single-thread scenario, 20 December](https://github.com/Blosc/c-blosc2/issues/814#issuecomment-7884342091). He suggested that 256 KiB blocks could help with a single decoder thread, that the comparison could reverse when most cores are used, and that changing the default on the basis of the thread count could also change the compression ratio.

## Numcodecs and Zarr

- [Numcodecs source, commit `3383351a4e6bd28a6f3b1c6fdfa7441358bd8693`, lines 407–441](https://github.com/zarr-developers/numcodecs/blob/3383351a4e6bd28a6f3b1c6fdfa7441358bd8693/src/numcodecs/blosc.pyx#L407-L441). With the default `use_threads=None`, internal Blosc threads are enabled only in the main thread of the main process. The fork check also forces single-threaded contextual functions to avoid a hang if the module was imported before the fork. The user can set `use_threads=False`.
- [Numcodecs source, lines 387–395](https://github.com/zarr-developers/numcodecs/blob/3383351a4e6bd28a6f3b1c6fdfa7441358bd8693/src/numcodecs/blosc.pyx#L387-L395). The single-threaded path invokes `blosc_decompress_ctx(..., 1)` with the GIL released.
- [Zarr Blosc codec, commit `32dde8072511161bdb57c676d30e55b3f08150fe`, line 104](https://github.com/zarr-developers/zarr-python/blob/32dde8072511161bdb57c676d30e55b3f08150fe/src/zarr/codecs/blosc.py#L104). The codec explicitly sets `numcodecs.blosc.use_threads = False`. [Lines 199–200](https://github.com/zarr-developers/zarr-python/blob/32dde8072511161bdb57c676d30e55b3f08150fe/src/zarr/codecs/blosc.py#L199-L200) document the asyncio threading reason and [line 332](https://github.com/zarr-developers/zarr-python/blob/32dde8072511161bdb57c676d30e55b3f08150fe/src/zarr/codecs/blosc.py#L332) dispatches decoding through `asyncio.to_thread`.
- [Zarr's Dask guide, same commit, lines 257–294](https://github.com/zarr-developers/zarr-python/blob/32dde8072511161bdb57c676d30e55b3f08150fe/docs/user-guide/performance.md#L257-L294). The guide describes Dask's outer thread pool and advises controlling Zarr concurrency and worker counts to avoid contention. [Zarr 2.4.0 tutorial](https://zarr.readthedocs.io/en/v2.4.0/tutorial.html#configuring-blosc) documents single-threaded Blosc contextual mode for multithreaded programs and recommends disabling internal threads in multiprocess programs if necessary.

These are documented behavior of the wrappers around Blosc, rather than measurements of Zarr or Dask on this machine.

## Python-Blosc2 read-ahead

- [Python-Blosc2, commit `5bc4ee22e44bc11fb0bd11332ec33b57da055ea3`, lines 1335–1372](https://github.com/Blosc/python-blosc2/blob/5bc4ee22e44bc11fb0bd11332ec33b57da055ea3/src/blosc2/core.py#L1335-L1372). `set_prefetch` controls background read-ahead threads per slice, explicitly distinguishing them from the decoder threads. Its docstring describes eight independent concurrent readers, each with its own handle, and states that each reader can retain one decompression thread while using read-ahead.

## C-Blosc2 API used by this experiment

- [C-Blosc2 v3.10.0 pinned header lines 1325–1346](https://github.com/Blosc/c-blosc2/blob/b04e42ed53e432a4cb0834dbb12cd939b030f3f2/include/blosc2.h#L1325-L1346) defines the internal thread count in `blosc2_dparams` and initializes it to one by default. [Lines 1620–1656](https://github.com/Blosc/c-blosc2/blob/b04e42ed53e432a4cb0834dbb12cd939b030f3f2/include/blosc2.h#L1620-L1656) document the context decompression interface for concurrent use without the global lock.
- [C-Blosc2 v3.10.0 source lines 7370–7387](https://github.com/Blosc/c-blosc2/blob/b04e42ed53e432a4cb0834dbb12cd939b030f3f2/blosc/blosc2.c#L7370-L7387). The `BLOSC_NTHREADS` environment variable can override the explicitly supplied `dparams.nthreads`; the benchmark removes Blosc environment overrides.
- [C-Blosc2 v3.10.0 source lines 6337–6352](https://github.com/Blosc/c-blosc2/blob/b04e42ed53e432a4cb0834dbb12cd939b030f3f2/blosc/blosc2.c#L6337-L6352). The native shared-pool backend limits useful workers to the smaller of the requested internal thread count and the block count. The caller performs one worker's job.
- [C-Blosc2 v3.10.0 header lines 835–841](https://github.com/Blosc/c-blosc2/blob/b04e42ed53e432a4cb0834dbb12cd939b030f3f2/include/blosc2.h#L835-L841). Read-ahead threads and decompression threads serve separate tasks.

The benchmark runs the context interface over already loaded chunks. It establishes a controlled comparison of internal and externally parallel decoding, without measuring the storage read-ahead operation itself.
