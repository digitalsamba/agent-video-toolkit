SELECT l.state, c.scheduled-l.armed AS scheduled_s, h.committed-l.armed AS dispatch_s, r.recovered_at-l.armed AS recovered_s,
       f.state AS first_state, f.checked-l.armed AS first_s,
       l.attempted-l.deadline AS delay_s, l.acknowledged-l.armed AS acknowledged_s,
       l.absent-l.armed AS absent_s, l.checked-l.armed AS checked_s,
       (SELECT count(*) FROM fixture) AS remaining,
       CASE WHEN l.mode='fixture' AND l.state='instance_absent'
             AND h.label=l.label AND h.armed=l.armed AND h.deadline=l.deadline
             AND h.receipt=l.receipt AND h.receipt=123 AND l.deadline-l.armed=120
             AND h.committed BETWEEN l.armed AND l.deadline-60
             AND c.scheduled>=h.committed AND r.recovered_at BETWEEN c.scheduled AND c.scheduled+15
             AND r.recovered_at<=l.armed+75
             AND f.state='watching' AND f.checked BETWEEN r.recovered_at AND l.armed+75
             AND l.attempted-l.deadline BETWEEN 0 AND 75
             AND l.acknowledged>=l.attempted AND l.absent>l.acknowledged
             AND l.checked-l.absent>=60 AND NOT EXISTS(SELECT 1 FROM fixture)
            THEN 1 ELSE 0 END AS loss_passed
FROM lease l LEFT JOIN handoff h USING(slot)
LEFT JOIN scheduled_claim c USING(slot) LEFT JOIN recovered r USING(slot) LEFT JOIN first_check f USING(slot);
