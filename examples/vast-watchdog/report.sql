SELECT l.state, f.state AS first_state, f.checked-l.armed AS first_s,
       l.deadline-l.armed AS duration_s, l.attempted-l.deadline AS delay_s,
       l.acknowledged-l.armed AS acknowledged_s, l.absent-l.armed AS absent_s,
       l.checked-l.armed AS checked_s, (SELECT count(*) FROM fixture) AS remaining,
       CASE WHEN l.mode='fixture' AND l.state='instance_absent'
             AND f.state='watching' AND f.checked-l.armed BETWEEN 0 AND 75
             AND f.checked<l.deadline AND l.deadline-l.armed=120
             AND l.attempted-l.deadline BETWEEN 0 AND 75
             AND l.acknowledged>=l.attempted AND l.absent>l.acknowledged
             AND l.checked-l.absent>=60 AND NOT EXISTS(SELECT 1 FROM fixture)
            THEN 1 ELSE 0 END AS drill_passed
FROM lease l LEFT JOIN first_check f USING(slot);
