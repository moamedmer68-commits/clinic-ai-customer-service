DROP FUNCTION support_gov_process_notification_retry(uuid, jsonb, text);
ALTER FUNCTION queue_updates_support_retry_original(uuid, jsonb, text)
    RENAME TO support_gov_process_notification_retry;
DROP FUNCTION queue_updates_delivery(uuid, uuid, uuid, text, text);
DROP FUNCTION queue_updates_reminders(uuid, uuid, text);
DROP FUNCTION queue_updates_delay(uuid, uuid, uuid, integer, text);
DROP FUNCTION queue_updates_enqueue(appointments, text, text, integer);
DROP FUNCTION queue_updates_read_notice(uuid, integer, text);
DROP FUNCTION queue_updates_inbox(text);
DROP FUNCTION queue_updates_notice_json(notifications);
DROP FUNCTION queue_updates_set_preference(text, text, boolean, text, time, time, integer, text);
DROP FUNCTION queue_updates_preferences(text);
DROP FUNCTION queue_updates_preference_json(notification_preferences);
DROP FUNCTION queue_updates_branch(uuid, uuid, text);
DROP FUNCTION queue_updates_turn(text, text);
DROP FUNCTION queue_updates_decide(uuid, uuid, uuid, text, integer, text);
DROP FUNCTION queue_updates_match(uuid, uuid, uuid, text);
DROP FUNCTION queue_updates_capacity_open(appointment_slots);
DROP FUNCTION queue_updates_join(uuid, uuid, uuid, timestamptz, timestamptz, text, text, text);
DROP FUNCTION queue_updates_waiting(uuid, uuid, text);
DROP FUNCTION queue_updates_waiting_json(waiting_lists);
DROP FUNCTION queue_updates_audit_denial(text, text, text);
DROP TABLE queue_update_receipts, queue_update_audit, notification_preferences, waiting_lists;
DROP INDEX queue_updates_due_notification;
ALTER TABLE notifications DROP CONSTRAINT queue_updates_notification_boundary,
    DROP COLUMN queue_revision, DROP COLUMN queue_purpose, DROP CONSTRAINT notifications_channel_check;
ALTER TABLE notifications ADD CONSTRAINT notifications_channel_check
    CHECK (channel IN ('in_app', 'sms', 'email', 'whatsapp'));
