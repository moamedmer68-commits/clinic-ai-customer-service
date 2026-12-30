DROP FUNCTION approved_channel_workplaces();
DROP FUNCTION approved_channel_command(text, uuid, jsonb, text);
DROP FUNCTION approved_channel_receive(jsonb, text);
DROP FUNCTION approved_channel_deny(text, text);
DROP FUNCTION approved_channel_projection(approved_channel_links);
DROP TABLE approved_channel_audit, approved_channel_receipts, approved_channel_links;
