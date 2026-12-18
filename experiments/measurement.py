"""Shared process sampling for research runners; never changes model inputs."""
import threading
import time
import psutil


def measure(function, *args):
    process = psutil.Process()
    baseline = process.memory_info().rss
    peak = [baseline]
    stop = threading.Event()

    def sample():
        while not stop.wait(0.01):
            peak[0] = max(peak[0], process.memory_info().rss)

    monitor = threading.Thread(target=sample, daemon=True)
    cpu_before = process.cpu_times()
    start = time.perf_counter()
    monitor.start()
    try:
        value = function(*args)
    finally:
        stop.set()
        monitor.join()
    wall = time.perf_counter() - start
    cpu_after = process.cpu_times()
    peak[0] = max(peak[0], process.memory_info().rss)
    return value, {
        'wall_s': wall,
        'cpu_s': cpu_after.user + cpu_after.system - cpu_before.user - cpu_before.system,
        'peak_rss_bytes': peak[0],
        'rss_increase_bytes': max(0, peak[0] - baseline),
    }
