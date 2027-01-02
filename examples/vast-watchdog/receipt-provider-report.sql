SELECT (SELECT count(*) FROM request) AS requests,
       (SELECT count(*) FROM provider_event) AS creations,
       (SELECT count(*) FROM fixture) AS remaining;
