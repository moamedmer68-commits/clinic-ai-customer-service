import { Building2, DoorOpen } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type MouseEvent } from "react";
import { Brand } from "../../ui/brand/Brand";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { initialLocale, LocaleProvider, useLocale } from "../../ui/locale/LocaleProvider";
import { workplaceApi, WorkplaceError, type Login, type Workplace } from "./api";
import { useCommand, WorkplaceProblem } from "./controls";
import { InvitationReview } from "./InvitationReview";
import { labelFor, roleFor, workplaceCopy } from "./messages";
import { SignIn } from "./SignIn";
import { canManage, TeamPanel } from "./TeamPanel";
import "../../ui/tokens.css";
import "../../ui/typography.css";
import "../../ui/layout.css";
import "../../ui/motion.css";
import "./workplace.css";

const selectPath = "/work/select";
const teamPath = "/work/team";
const scopeKey = (scope: Workplace) => scope.clinic_id + ":" + scope.branch_id;

export default function Team() {
  const [locale, setLocale] = useState(initialLocale);
  return <LocaleProvider locale={locale}>
    <WorkplaceShell onLanguage={() => setLocale((prior) => prior === "ar-EG" ? "en-EG" : "ar-EG")} />
  </LocaleProvider>;
}

function WorkplaceShell({ onLanguage }: { onLanguage: () => void }) {
  const { locale } = useLocale();
  const copy = workplaceCopy(locale);
  const [path, setPath] = useState(() => location.pathname);
  const [session, setSession] = useState<Login>();
  const [selection, setSelection] = useState("");
  const [workplaces, setWorkplaces] = useState<Workplace[]>();
  const [problem, setProblem] = useState<unknown>(null);
  const [generation, setGeneration] = useState(0);
  const [reauthenticate, setReauthenticate] = useState(false);
  const main = useRef<HTMLElement>(null);
  const pathChange = useRef(false);
  const revalidate = useCallback(() => {
    setWorkplaces(undefined);
    setProblem(null);
    setGeneration((value) => value + 1);
  }, []);
  const signedOut = useCallback((expired = true) => {
    setSession(undefined);
    setSelection("");
    setWorkplaces(undefined);
    setProblem(null);
    setReauthenticate(expired);
  }, []);
  const requireSignIn = useCallback(() => signedOut(), [signedOut]);
  const command = useCommand(requireSignIn);
  const scope = workplaces?.find((item) => scopeKey(item) === selection);
  const showTeam = path === teamPath && Boolean(scope && canManage(scope));

  useEffect(() => {
    if (!session) return;
    const controller = new AbortController();
    workplaceApi.workplaces(locale, controller.signal).then((items) => {
      if (controller.signal.aborted) return;
      setWorkplaces(items);
      setSelection((key) => items.some((item) => scopeKey(item) === key) ? key : "");
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      if (error instanceof WorkplaceError && error.status === 401) requireSignIn();
      else {
        setWorkplaces(undefined);
        setProblem(error);
      }
    });
    return () => controller.abort();
  }, [session, locale, generation, requireSignIn]);

  useEffect(() => {
    function returnToPage() {
      if (document.visibilityState === "visible" && session) revalidate();
    }
    function handleBack() {
      if (![selectPath, teamPath].includes(location.pathname)) {
        location.reload();
        return;
      }
      pathChange.current = true;
      setPath(location.pathname);
      if (session) revalidate();
    }
    document.addEventListener("visibilitychange", returnToPage);
    window.addEventListener("popstate", handleBack);
    return () => {
      document.removeEventListener("visibilitychange", returnToPage);
      window.removeEventListener("popstate", handleBack);
    };
  }, [session, revalidate]);

  useEffect(() => {
    if (!pathChange.current) return;
    pathChange.current = false;
    main.current?.focus();
  }, [path]);

  function navigate(event: MouseEvent<HTMLAnchorElement>, next: string, workplace?: Workplace) {
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (workplace) setSelection(scopeKey(workplace));
    if (next === path) return;
    history.pushState(null, "", next + location.search);
    pathChange.current = true;
    setPath(next);
  }

  function signOut() {
    if (!session) return;
    void command.run(async () => {
      await workplaceApi.logout({ locale, csrf: session.csrf_token });
      signedOut(false);
    });
  }

  return <div className="cd-shell cd-workplace">
    <a className="cd-skip" href="#workplace-main">{copy.skip}</a>
    <header className="cd-grant-header">
      <div className="cd-container cd-grant-header-inner">
        <Brand locale={locale} />
        {session && <nav className="cd-grant-nav" aria-label={copy.navigation}>
          <a href={selectPath} onClick={(event) => navigate(event, selectPath)} aria-current={!showTeam ? "page" : undefined}>
            {copy.workspace}
          </a>
          {scope && canManage(scope) && <a href={teamPath} onClick={(event) => navigate(event, teamPath)}
            aria-current={showTeam ? "page" : undefined}>{copy.team}</a>}
        </nav>}
        <div className="cd-grant-header-actions">
          <Button variant="quiet" onClick={onLanguage} lang={locale === "ar-EG" ? "en" : "ar"}>{copy.language}</Button>
          {session && <Button variant="quiet" onClick={signOut} busy={command.busy} aria-label={copy.signOut}>
            <DoorOpen aria-hidden="true" size={18} />{copy.signOut}
          </Button>}
        </div>
      </div>
    </header>
    <main id="workplace-main" className="cd-container cd-grant-main" ref={main} tabIndex={-1}>
      <WorkplaceProblem error={command.error} />
      {!session ? <>
        {reauthenticate && <Feedback phase="expired" title={copy.readyToSignIn} />}
        <SignIn onSignIn={(next) => {
          setReauthenticate(false);
          setSession(next);
        }} />
      </> : <>
        {showTeam && scope ? <TeamPanel key={scopeKey(scope)} session={session} scope={scope}
          onUnauthorized={requireSignIn} onAccessChanged={revalidate} /> : <>
          <div className="cd-grant-team-heading">
            <div><h1>{copy.choose}</h1><p className="cd-grant-muted cd-prose">{copy.chooseHint}</p></div>
            <Button variant="secondary" onClick={revalidate}>{copy.refresh}</Button>
          </div>
          {problem ? <WorkplaceProblem error={problem} retry={revalidate} signIn={requireSignIn} />
            : !workplaces ? <Feedback phase="loading" title={copy.loading} />
              : workplaces.length ? <ul className="cd-grant-workplaces">
                {workplaces.map((workplace) => <li className="cd-grant-card" key={scopeKey(workplace)}>
                  <Building2 size={24} aria-hidden="true" />
                  <div>
                    <h2><bdi>{labelFor(workplace.clinic_label, locale)}</bdi></h2>
                    <p><bdi>{labelFor(workplace.branch_label, locale)}</bdi></p>
                    <ul className="cd-grant-role-list">{workplace.role_codes.map((role) =>
                      <li key={role}>{roleFor(copy, role)}</li>,
                    )}</ul>
                  </div>
                  {canManage(workplace) && <a className="cd-grant-link" href={teamPath}
                    aria-label={copy.goToTeam + " · " + labelFor(workplace.clinic_label, locale) + " · " + labelFor(workplace.branch_label, locale)}
                    onClick={(event) => navigate(event, teamPath, workplace)}>{copy.goToTeam}</a>}
                </li>)}
              </ul> : <Feedback phase="empty" title={copy.none} description={copy.noneHint} />}
          <InvitationReview session={session} onUnauthorized={requireSignIn} onAccepted={revalidate} />
        </>}
      </>}
    </main>
  </div>;
}
