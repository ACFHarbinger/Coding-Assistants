SELECT rt.name, r.name, s.location
FROM resources r
JOIN resource_types rt ON r.resource_type_id = rt.id
LEFT JOIN storages s ON r.storage_id = s.id
WHERE rt.name IN ({placeholders}) AND r.status = 1
ORDER BY rt.name, r.name
