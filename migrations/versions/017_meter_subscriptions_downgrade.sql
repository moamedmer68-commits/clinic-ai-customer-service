DROP TRIGGER subscription_branch_growth ON branches;
DROP TRIGGER subscription_doctor_growth ON doctor_branches;
DROP TRIGGER subscription_invitation_growth ON invitations;
DROP TRIGGER subscription_conversation_growth ON conversations;
DROP FUNCTION subscription_enforce_growth();
DROP FUNCTION subscription_owner_command(uuid, text, jsonb, text);
DROP FUNCTION subscription_post_event(jsonb, text);
DROP FUNCTION subscription_due_renewals(integer, text);
DROP FUNCTION subscription_usage_view(uuid, subscriptions, timestamptz);
DROP FUNCTION subscription_staff_seats(uuid, timestamptz);
DROP FUNCTION subscription_state(subscriptions, timestamptz);
DROP FUNCTION subscription_record_denial(text, text, text);
DROP FUNCTION subscription_catalog();
DROP FUNCTION subscription_workplaces();
DROP FUNCTION subscription_plans();
DROP TABLE subscription_command_receipts, subscription_audit, subscription_usage, subscription_events,
    subscription_invoices, subscription_quotes, subscriptions;
