DROP FUNCTION platform_admin_read(text, text);
DROP FUNCTION platform_admin_propose(uuid, jsonb, text);
DROP FUNCTION platform_admin_decide(uuid, jsonb, text);
DROP FUNCTION platform_admin_branding(uuid, jsonb, text);
DROP FUNCTION platform_admin_export(text, uuid, jsonb, text);
DROP FUNCTION platform_admin_project(platform_decisions);
DROP FUNCTION platform_admin_denial(text, text, text);
DROP FUNCTION platform_admin_is_reviewer(uuid);
DROP TABLE platform_audit_exports, platform_admin_audit, platform_decisions;
