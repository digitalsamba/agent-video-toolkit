SELECT l.state,d.sent-l.armed AS sent_s,a.seen-l.armed AS first_s,b.seen-l.armed AS second_s,
       l.attempted-l.deadline AS delay_s,l.acknowledged-l.armed AS acknowledged_s,
       l.absent-l.armed AS absent_s,l.checked-l.armed AS checked_s,
       CASE WHEN NOT EXISTS(SELECT 1 FROM incident) AND l.mode='fixture' AND l.state='instance_absent' AND l.deadline=l.armed+300
             AND d.scheduled>=l.armed AND d.sent-d.scheduled BETWEEN 0 AND 15 AND d.sent<l.armed+75
             AND a.created>=d.sent AND a.created<l.armed+75 AND a.scheduled>=l.armed+135
             AND a.event=b.event AND a.created=b.created AND a.contract=b.contract AND b.contract=l.receipt
             AND b.scheduled-a.scheduled>=60 AND b.seen-a.seen>=45
             AND f.state='watching' AND f.checked BETWEEN b.seen-15 AND b.seen AND b.seen<l.deadline
             AND l.attempted-l.deadline BETWEEN 0 AND 75 AND l.acknowledged>=l.attempted
             AND l.absent>l.acknowledged AND l.checked-l.absent>=60
            THEN 1 ELSE 0 END AS controller_passed
FROM lease l LEFT JOIN dispatch d USING(slot) LEFT JOIN observation a ON a.ordinal=1
LEFT JOIN observation b ON b.ordinal=2 LEFT JOIN first_check f USING(slot);
