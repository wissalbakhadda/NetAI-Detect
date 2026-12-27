CREATE TABLE faults (
    fault_id   BIGSERIAL PRIMARY KEY,                          
    device_id  BIGINT NOT NULL REFERENCES devices(device_id),  
    fault_type VARCHAR(50) NOT NULL,                           
    details    VARCHAR(100),                                   
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP, 
    ended_at   TIMESTAMPTZ                                     
);