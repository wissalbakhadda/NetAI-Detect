"""
NetAIDetect - collector agent

Runs on each router VM. Every few seconds it:
  1. pings a target to measure latency, packet loss and jitter,
  2. measures the traffic on the network adapter (throughput, bandwidth usage),
  3. sends everything as JSON to the API, which stores it in PostgreSQL.

Settings of the router are in config.py (copy config.example.py first).
"""

import re
import subprocess
import time

import psutil
import requests

import config


def measure_ping():
    """Ping the target 4 times and return (latency_ms, packet_loss_percent, jitter_ms)."""
    result = subprocess.run(
        ["ping", "-c", "4", "-i", "0.2", "-W", "1", config.TARGET_IP],
        capture_output=True,
        text=True,
    )
    text = result.stdout

    latency = None      # None = no answer, the API accepts empty values
    jitter = None
    loss = 100.0        # if ping gives nothing at all, we consider 100% loss

    # Line example: "4 packets transmitted, 4 received, 0% packet loss, time 603ms"
    found = re.search(r"([\d.]+)% packet loss", text)
    if found:
        loss = float(found.group(1))

    # Line example: "rtt min/avg/max/mdev = 0.634/0.762/0.856/0.092 ms"
    found = re.search(r"= [\d.]+/([\d.]+)/[\d.]+/([\d.]+) ms", text)
    if found:
        latency = float(found.group(1))   # average round-trip time
        jitter = float(found.group(2))    # mdev = how much the latency varies

    return latency, loss, jitter


def read_bytes():
    """Total bytes received + sent so far on the adapter (a counter that only grows)."""
    counters = psutil.net_io_counters(pernic=True)[config.INTERFACE]
    return counters.bytes_recv + counters.bytes_sent


# Stop with a clear message if the adapter name is wrong
if config.INTERFACE not in psutil.net_io_counters(pernic=True):
    raise SystemExit("Adapter '" + config.INTERFACE + "' not found. Run 'ip a' and fix INTERFACE in config.py")

# Starting point for the traffic measurement
last_bytes = read_bytes()
last_time = time.time()

while True:
    # 1. Network quality
    latency, loss, jitter = measure_ping()

    # 2. Traffic since the previous reading, converted to megabits per second
    now_bytes = read_bytes()
    now_time = time.time()
    throughput = (now_bytes - last_bytes) * 8 / 1_000_000 / (now_time - last_time)
    last_bytes = now_bytes
    last_time = now_time

    # Bandwidth usage in %: how much of the adapter capacity is used (max 100)
    bandwidth = min(100.0, throughput / config.CAPACITY_MBPS * 100)

    # 3. One reading = one dictionary, sent as JSON
    data = {
        "name": config.ROUTER_NAME,
        "ip": config.ROUTER_IP,
        "location": config.LOCATION,
        "latency_ms": latency,
        "packet_loss": loss,
        "jitter_ms": jitter,
        "throughput_mbps": round(throughput, 4),
        "bandwidth": round(bandwidth, 4),
    }
    print(data)

    # 4. Send it to the API (if the API is down, print the error and keep running)
    try:
        answer = requests.post(config.API_URL, json=data, timeout=5)
        print("sent, API answered:", answer.status_code, answer.text)
    except Exception as error:
        print("could not send:", error)

    time.sleep(config.INTERVAL)