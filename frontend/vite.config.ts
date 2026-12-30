import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

const patientPath = /^\/api\/(patients\/(register|login|me|me\/export|me\/sessions(\/[A-Za-z0-9_-]+)?|logout|password-reset\/request|password-reset\/confirm)|patient\/execute)$/;
const publicDirectoryPath = /^\/api\/v1\/directory\/(?:(?:doctors|clinics)(?:\/[a-z0-9-]{1,80})?|specializations|areas|governorates)$/;
const schedulingPath = /^\/api\/v1\/(?:auth\/(?:login|logout|mfa\/verify)|me\/workplaces|clinics\/[^/]+\/branches\/[^/]+\/(?:hours|slots|exceptions(?:\/(?:preview|[^/]+(?:\/reopen)?))?))$/;
const bookingPath = /^\/api\/v1\/(?:operations\/lookup|visits\/[^/]+|clinics\/[^/]+\/branches\/[^/]+\/(?:patients|holds|slots|appointments(?:\/[^/]+(?:\/(?:confirm|cancel|reschedule))?)?))$/;
const patientPortalPath = /^\/api\/v1\/(?:auth\/(?:register|login|logout)|me(?:\/appointments)?|tickets(?:\/[^/]+(?:\/(?:replies|close))?)?|operations\/lookup|visits\/[^/]+|clinics\/[^/]+\/branches\/[^/]+\/(?:holds|slots|appointments(?:\/[^/]+(?:\/(?:confirm|cancel|reschedule))?)?))$/;
const privacyRightsPath = /^\/api\/v1\/(?:auth\/(?:login|logout|mfa\/verify)|me(?:\/(?:consents|contact-correction|privacy-requests(?:\/[^/]+(?:\/reissue)?)?))?|files\/[^/]+|admin\/privacy\/(?:requests|holds(?:\/[^/]+\/release)?|retention-rules|tombstones\/replay|audit|[^/]+\/decision))$/;
const clinicShiftPath = /^\/api\/v1\/(?:auth\/(?:login|logout|mfa\/verify)|me(?:\/workplaces)?|clinics\/[^/]+\/branches\/[^/]+\/(?:slots|patients|appointments(?:\/[^/]+(?:\/(?:transition|confirm|cancel|reschedule))?)?|queue(?:\/[^/]+\/call)?|invoices|cash|receipts\/[^/]+|payments\/[^/]+\/refund|expenses|close(?:\/[^/]+\/approve)?))$/;
const supportGovernancePath = /^\/api\/v1\/(?:auth\/(?:login|logout|mfa\/verify)|support\/(?:cases(?:\/(?:escalate-overdue|[^/]+(?:\/(?:replies|access))?))?|grants\/[^/]+\/revoke|notifications\/[^/]+\/retry)|clinics\/[^/]+\/(?:audit|branches\/[^/]+\/(?:handoffs|support-routing|alerts(?:\/[^/]+\/ack)?))|admin\/(?:overview|health|settings\/flags|audit|users))$/;
const sandboxPaymentPath = /^\/api\/v1\/(?:me\/(?:payment-quotes\/[^/]+|payments(?:\/[^/]+(?:\/(?:confirm|simulate))?)?)|callbacks\/payments\/sandbox|admin\/payments|clinics\/[^/]+\/branches\/[^/]+\/(?:checkout|settlements|refunds(?:\/[^/]+\/approve)?))$/;
const subscriptionsPath = /^\/api\/v1\/(?:plans|subscriptions\/workplaces|clinics\/[^/]+\/(?:usage|subscription(?:\/(?:export|preview|change|checkout|cancel|invoices\/[^/]+\/simulate))?))$/;
const platformAdminPath = /^\/api\/v1\/(?:admin\/platform\/(?:[a-z]+|decisions\/[^/]+|settings\/decisions|clinics\/[^/]+\/decisions|audit\/exports(?:\/[^/]+\/(?:download|revoke))?)|clinics\/[^/]+\/branding|auth\/(?:login|mfa\/verify))$/;
const outcomesPath = /^\/api\/v1\/(?:me\/workplaces|visits\/[^/]+|admin\/(?:moderation(?:\/[^/]+\/decision)?|reports\/[a-z]+)|reviews\/[^/]+\/(?:reports|appeals)|clinics\/[^/]+\/(?:reports\/usage|branches\/[^/]+\/(?:reviews|reports\/[a-z]+|appointments\/[^/]+\/review)))$/;
const approvedChannelPath = /^\/api\/v1\/(?:admin\/integrations(?:\/[^/]+\/decision)?|integrations\/workplaces|clinics\/[^/]+\/integrations(?:\/[^/]+)?)$/;
const aiReceptionistPath = /^\/api\/v1\/(?:me\/conversations|clinics\/[^/]+\/(?:receptionist(?:\/preview)?|knowledge(?:\/[^/]+\/(?:publish|withdraw))?|conversations(?:\/[^/]+(?:\/(?:messages|handoff))?)?|handoffs(?:\/[^/]+\/acknowledge)?|branches\/[^/]+\/actions\/[^/]+\/decision))$/;

const queueUpdatesPath = /^\/api\/v1\/(?:me\/(?:queue\/[A-Za-z0-9_-]+|notification-preferences|notifications(?:\/[^/]+\/read)?)|clinics\/[^/]+\/branches\/[^/]+\/(?:waitlist(?:\/(?:match|[^/]+\/(?:accept|decline|leave)))?|queue\/events|delay-notices|queue-reminders|queue-notifications(?:\/[^/]+\/simulate)?|queue-outbox\/[^/]+\/replay))$/;
const localDiscoveryPublicPath = /^\/api\/v1\/directory\/(?:nearby|insurers|local-doctors|doctors\/[a-z0-9-]{1,80}\/reviews)$/;
const localDiscoveryStaffPath = /^\/api\/v1\/clinics\/[^/]+\/branches\/[^/]+\/(?:insurance|coordinates)$/;
const delegatedAccessPath = /^\/api\/v1\/(?:me\/(?:favorites(?:\/[^/]+)?|delegations(?:\/[^/]+(?:\/appointments(?:\/[^/]+(?:\/cancel)?)?)?)?)|admin\/delegations\/[^/]+\/decision|clinics\/[^/]+\/branches\/[^/]+\/delegated-appointments)$/;
const patientFavoritesPath = /^\/api\/v1\/me\/favorites(?:\/[^/]+)?$/;

export default defineConfig(({ mode }) => {
  const gallery = mode === "shell" || process.env.VITE_CAREDESK_SHELL_GALLERY === "1";
  const env = loadEnv(mode, process.cwd(), "VITE_");
  const workplace = env.VITE_WORKPLACE_GRANTS_ENABLED === "1";
  const discovery = env.VITE_PROVIDER_DISCOVERY_ENABLED === "1";
  const scheduling = env.VITE_DOCTOR_INVENTORY_ENABLED === "1";
  const booking = env.VITE_BOOKING_AUTHORITY_ENABLED === "1";
  const patientPortal = env.VITE_PATIENT_PORTAL_ENABLED === "1";
  const privacyRights = env.VITE_PRIVACY_RIGHTS_ENABLED === "1";
  const clinicShift = env.VITE_CLINIC_SHIFT_ENABLED === "1";
  const supportGovernance = env.VITE_SUPPORT_GOVERNANCE_ENABLED === "1";
  const sandboxPayments = env.VITE_SANDBOX_PAYMENTS_ENABLED === "1";
  const subscriptions = env.VITE_SUBSCRIPTIONS_ENABLED === "1";
  const platformAdmin = env.VITE_PLATFORM_ADMIN_ENABLED === "1";
  const outcomes = env.VITE_OUTCOMES_ENABLED === "1";
  const approvedChannel = env.VITE_APPROVED_CHANNEL_ENABLED === "1";
  const aiReceptionist = env.VITE_AI_RECEPTIONIST_ENABLED === "1";
  const queueUpdates = env.VITE_QUEUE_UPDATES_ENABLED === "1";
  const localDiscovery = env.VITE_LOCAL_DISCOVERY_ENABLED === "1";
  const delegatedAccess = env.VITE_DELEGATED_ACCESS_ENABLED === "1";
  const patientFavorites = env.VITE_PATIENT_FAVORITES_ENABLED === "1";
  return {
  plugins: [react()],
  define: gallery ? { "import.meta.env.VITE_CAREDESK_SHELL_GALLERY": JSON.stringify("1") } : undefined,
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: gallery ? undefined : {
      "^/(api|staff)/": {
        bypass(request) {
          const path = (request.url ?? "").split("?")[0];
          const directory = (discovery && publicDirectoryPath.test(path))
            || (localDiscovery && localDiscoveryPublicPath.test(path));
          const allowedV1 = (workplace && /^\/api\/v1(?:\/|$)/.test(path))
            || (scheduling && schedulingPath.test(path))
            || (booking && bookingPath.test(path))
            || (patientPortal && patientPortalPath.test(path))
            || (privacyRights && privacyRightsPath.test(path))
            || (clinicShift && clinicShiftPath.test(path))
            || (supportGovernance && supportGovernancePath.test(path))
            || (sandboxPayments && sandboxPaymentPath.test(path))
            || (subscriptions && subscriptionsPath.test(path))
            || (platformAdmin && platformAdminPath.test(path))
            || (outcomes && outcomesPath.test(path))
            || (approvedChannel && approvedChannelPath.test(path))
            || (aiReceptionist && aiReceptionistPath.test(path))
            || (queueUpdates && queueUpdatesPath.test(path))
            || (localDiscovery && localDiscoveryStaffPath.test(path))
            || (delegatedAccess && delegatedAccessPath.test(path))
            || (patientFavorites && patientFavoritesPath.test(path));
          if (!directory && !allowedV1 && !patientPath.test(path)) return false;
          delete request.headers["x-api-key"];
          delete request.headers["x-staff-review-key"];
          if (directory) {
            delete request.headers.authorization;
            delete request.headers.cookie;
          }
        },
        target: "http://127.0.0.1:" + (process.env.CAREDESK_TEST_API_PORT || "8003"),
        changeOrigin: true,
        rewrite: (path) => {
          const clean = path.split("?")[0];
          if ((workplace && /^\/api\/v1(?:\/|$)/.test(path)) ||
              (discovery && publicDirectoryPath.test(clean)) ||
              (scheduling && schedulingPath.test(clean)) ||
              (booking && bookingPath.test(clean)) ||
              (patientPortal && patientPortalPath.test(clean)) ||
              (privacyRights && privacyRightsPath.test(clean)) ||
              (clinicShift && clinicShiftPath.test(clean)) ||
              (supportGovernance && supportGovernancePath.test(clean)) ||
              (sandboxPayments && sandboxPaymentPath.test(clean)) ||
              (subscriptions && subscriptionsPath.test(clean)) ||
              (platformAdmin && platformAdminPath.test(clean)) ||
              (outcomes && outcomesPath.test(clean)) ||
              (approvedChannel && approvedChannelPath.test(clean)) ||
              (aiReceptionist && aiReceptionistPath.test(clean)) ||
              (queueUpdates && queueUpdatesPath.test(clean)) ||
              (localDiscovery && (localDiscoveryPublicPath.test(clean) || localDiscoveryStaffPath.test(clean))) ||
              (delegatedAccess && delegatedAccessPath.test(clean)) ||
              (patientFavorites && patientFavoritesPath.test(clean))) return path;
          return path.replace(/^\/api/, "");
        },
      },
    },
  },
  };
});
