"""NVML for the reader-control processes: the real card through pynvml, or a simulated card shared by every process
of a dry run (--fake DIR).

The simulated card behaves as the RTX 5080 did on 2026-12-06: one energy counter for all processes, and every read
of it, by anyone, takes LOSS_MJ away from what later reads see. Reading power, temperature or the clock costs nothing.
State is two files in DIR, so separate processes share it without a lock:
  fake_power.txt   the card's power in W (written by load.py --fake; meters.py --fake reads the same file)
  fake_reads       one byte appended per counter read
The counter is power x time since fake_t0 minus the losses; power must not change inside a window."""
import os, time

LOSS_MJ = 1900.0

class Real:
    def __init__(self, gpu=0):
        import pynvml as n
        self.n = n; n.nvmlInit(); self.h = n.nvmlDeviceGetHandleByIndex(gpu)
    def energy_mj(self): return self.n.nvmlDeviceGetTotalEnergyConsumption(self.h)
    def power_mw(self): return self.n.nvmlDeviceGetPowerUsage(self.h)
    def temp_c(self): return self.n.nvmlDeviceGetTemperature(self.h, self.n.NVML_TEMPERATURE_GPU)
    def sm_mhz(self): return self.n.nvmlDeviceGetClockInfo(self.h, self.n.NVML_CLOCK_SM)
    def util(self): return self.n.nvmlDeviceGetUtilizationRates(self.h).gpu
    def info(self):
        n = self.n; s = lambda x: x.decode() if isinstance(x, bytes) else x
        return {"name": s(n.nvmlDeviceGetName(self.h)), "driver": s(n.nvmlSystemGetDriverVersion()),
                "nvml": s(n.nvmlSystemGetNVMLVersion()), "binding": getattr(n, "__version__", None)}

class Fake:
    def __init__(self, d):
        self.d = d; self.reads = os.path.join(d, "fake_reads"); t0 = os.path.join(d, "fake_t0")
        try:
            fd = os.open(t0, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, repr(time.time()).encode()); os.close(fd)
        except FileExistsError:
            pass
        for _ in range(50):          # another process may be writing it right now
            try: self.t0 = float(open(t0).read()); break
            except ValueError: time.sleep(0.01)
    def _w(self):
        try: return float(open(os.path.join(self.d, "fake_power.txt")).read())
        except Exception: return 40.0
    def energy_mj(self):
        fd = os.open(self.reads, os.O_CREAT | os.O_APPEND | os.O_WRONLY); os.write(fd, b"x"); os.close(fd)
        return int(self._w() * (time.time() - self.t0) * 1000.0 - LOSS_MJ * os.path.getsize(self.reads))
    def power_mw(self): return int(self._w() * 1000)
    def temp_c(self): return int(os.environ.get("E1_FAKE_TEMP_C", "60"))
    def sm_mhz(self): return 2800
    def util(self): return 99
    def info(self): return {"name": "fake GPU", "driver": "fake", "nvml": "fake", "binding": None}

def open_gpu(fake=None, gpu=0):
    return Fake(fake) if fake else Real(gpu)

def wait_until(target):
    """Sleep to a time.perf_counter() target: coarse sleep, then spin for the last 1.5 ms (as the 6 December scripts)."""
    while True:
        rem = target - time.perf_counter()
        if rem <= 0: return
        if rem > 0.002: time.sleep(rem - 0.0015)

def put(path, text):
    """Write a small file in one step, so a reader never sees half of it."""
    with open(path + ".part", "w") as f: f.write(text)
    os.replace(path + ".part", path)
