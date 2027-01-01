INSERT INTO lease(slot,mode,label,armed,deadline,receipt)
VALUES(1,'fixture','v1-'||lower(hex(randomblob(16))),unixepoch(),unixepoch()+120,123);
INSERT INTO fixture SELECT receipt,label FROM lease WHERE mode='fixture';
