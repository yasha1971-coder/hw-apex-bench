import sys, time
import numpy as np
sys.path.insert(0, sys.argv[1])
import numcodecs.blosc as b
b.use_threads = False
print(b.LIBRARY, b.VERSION_STRING)
def mbs(f, n, reps=40):
    f(); best = 1e9
    for _ in range(reps):
        t = time.perf_counter(); f(); best = min(best, time.perf_counter() - t)
    return n / best / 1e6
rng = np.random.default_rng(0)
cases = [("uint16 1MiB", np.cumsum(rng.integers(0, 3, 2**19)).astype('u2')),
         ("float32 1MiB", np.cumsum(rng.normal(scale=1e-3, size=2**18)).astype('f4')),
         ("float64 1MiB", np.cumsum(rng.normal(scale=1e-3, size=2**17))),
         ("uint16 16MiB", np.cumsum(rng.integers(0, 3, 2**23)).astype('u2'))]
for cname in ("lz4", "blosclz"):
    for name, a in cases:
        raw = a; n = a.nbytes
        enc = b.compress(raw, cname.encode(), 5, b.SHUFFLE)
        e = mbs(lambda: b.compress(raw, cname.encode(), 5, b.SHUFFLE), n)
        d = mbs(lambda: b.decompress(enc), n)
        _, _, memcpyed = b._cbuffer_metainfo(enc)
        print(f"{cname:8s} {name:13s} ratio {n/len(enc):5.1f} memcpy={memcpyed} encode {e:7.0f}  decode {d:7.0f} MB/s")
