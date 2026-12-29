-- Restore the preceding revision's directory identity and keep its grants.
CREATE OR REPLACE FUNCTION directory_identity() RETURNS TABLE (
    actor_id uuid, session_id uuid, link_id uuid, identity_version integer,
    link_version integer, session_version integer
) LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, @schema@, pg_temp AS $$
    SELECT u.id, s.id, l.id, u.auth_version, l.version, s.version
    FROM sessions s JOIN users u ON u.id = s.user_id
    JOIN staff_links l ON l.user_id = u.id
    WHERE s.token_digest = current_setting('caredesk.token_digest', true)
      AND l.legacy_staff_id::text = current_setting('caredesk.legacy_staff_id', true)
      AND u.status = 'active' AND s.auth_version = u.auth_version
      AND s.revoked_at IS NULL AND l.revoked_at IS NULL
      AND s.expires_at > statement_timestamp()
      AND s.created_at + interval '8 hours' > statement_timestamp()
      AND s.last_seen_at + interval '15 minutes' > statement_timestamp()
$$;
