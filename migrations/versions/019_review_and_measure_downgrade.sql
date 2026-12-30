DROP FUNCTION outcome_review_command(text, jsonb, text);
DROP FUNCTION outcome_report(uuid, uuid, text, date, text);
DROP FUNCTION outcome_denial(text, text);
DROP FUNCTION local_discovery_doctor_reviews(uuid, text);
DROP FUNCTION local_discovery_published_snapshot(date, text, text);
DROP FUNCTION outcome_public_rating_allowed(uuid, integer);
DROP TRIGGER outcome_review_erase ON patients;
DROP FUNCTION outcome_review_erasure();
DROP TABLE outcome_audit, outcome_review_cases;
