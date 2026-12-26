import os
import psycopg2
from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional

load_dotenv()
app = FastAPI()

# The data that each router sends (the JSON)
class Reading(BaseModel):
    name: str
    ip: str
    location: Optional[str] = None
    latency_ms: Optional[float] = None
    packet_loss: Optional[float] = None
    jitter_ms: Optional[float] = None
    throughput_mbps: float
    bandwidth: float

# Connect to PostgreSQL using the setting in the .env file
def connect():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )

# This function runs each time a router sends a reading
@app.post("/metrics")
def receive(r: Reading):
    conn = connect()
    cur = conn.cursor()

    # Step 1: does this router already exist in "devices"?
    cur.execute("SELECT device_id FROM devices WHERE ip_address = %s", (r.ip,))
    row = cur.fetchone()

    if row is None:
        # No : create it
        cur.execute(
            "INSERT INTO devices (device_name, device_type, ip_address, location)"
            "VALUES (%s, 'router', %s, %s) RETURNING device_id",
            (r.name, r.ip, r.location),
        )
        row = cur.fetchone()
    device_id = row[0]

    # Step 2: save the measurements in "metrics"
    cur.execute(
        "INSERT INTO metrics (device_id, latency_ms, packet_loss, throughput_mbps, bandwidth, jitter_ms) VALUES (%s, %s, %s, %s, %s, %s)",
        (device_id, r.latency_ms, r.packet_loss, r.throughput_mbps, r.bandwidth, r.jitter_ms),
    )

    conn.commit() # make the changes permanent
    cur.close()
    conn.close()
    return {"status": "ok"}

