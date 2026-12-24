"""Bounds on the single rental. No catalog, billing or volume API calls."""
from pathlib import Path
import math
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'gpu-vram'))
import runpod as pod

MAX_HOURLY = 4.90
DISK_GB = 40
# https://docs.runpod.io/pods/pricing — temporary container disk. Assume 30 days.
DISK_HOURLY = DISK_GB * 0.10 / (30 * 24)
DEADLINE = 23
WORKER_MINUTES = 20
RESERVE_SECONDS = 120
BUDGET = 2.0

def check(key):
    if not key:
        raise ValueError('missing Runpod credential')
    if not (0 < WORKER_MINUTES * 60 < DEADLINE * 60 - RESERVE_SECONDS and
            120 <= RESERVE_SECONDS and DEADLINE <= 23 and 0 < MAX_HOURLY <= 4.90 and
            (MAX_HOURLY+DISK_HOURLY)*DEADLINE/60 < BUDGET <= 2.0):
        raise ValueError('deadline budget gate')
    if list(pod.owned_pods(key)):
        raise ValueError('Account has a current Pod. No concurrent allocation.')

def price(row):
    rate = row.get('cost')
    if isinstance(rate, bool) or not isinstance(rate, (int,float,str)):
        raise ValueError('missing hourly price')
    rate = float(rate)
    if not math.isfinite(rate) or rate <= 0:
        raise ValueError('invalid hourly price')
    return rate
