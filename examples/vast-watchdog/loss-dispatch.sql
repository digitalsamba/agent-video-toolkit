-- Fixed synthetic receipt. Only the scheduled handler attaches it to the lease.
INSERT INTO handoff(slot,label,armed,deadline,receipt,committed)
SELECT slot,label,armed,deadline,123,unixepoch() FROM lease WHERE slot=1;
