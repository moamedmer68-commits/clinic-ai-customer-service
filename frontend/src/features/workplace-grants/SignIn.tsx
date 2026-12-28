import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button, Field, Password } from "../../ui/controls/Inputs";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { workplaceApi, type Login } from "./api";
import { useCommand, WorkplaceProblem } from "./controls";
import { workplaceCopy } from "./messages";

export function SignIn({ onSignIn }: { onSignIn: (session: Login) => void }) {
  const { locale } = useLocale();
  const copy = workplaceCopy(locale);
  const [challenge, setChallenge] = useState("");
  const codeInput = useRef<HTMLInputElement>(null);
  const command = useCommand();

  useEffect(() => {
    if (challenge) codeInput.current?.focus();
  }, [challenge]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const verification = challenge;
    void command.run(async () => {
      if (verification) {
        onSignIn(await workplaceApi.verify(locale, verification, String(data.get("code")).trim()));
        return;
      }
      const result = await workplaceApi.login(locale, String(data.get("email")).trim(), String(data.get("password")));
      form.reset();
      if (result.status === "mfa_required") setChallenge(result.challenge_token);
      else onSignIn(result);
    });
  }

  return <section className="cd-grant-card cd-grant-form" aria-labelledby="work-sign-in">
    <div>
      <h1 id="work-sign-in">{challenge ? copy.verify : copy.signIn}</h1>
      <p className="cd-grant-muted cd-prose">{challenge ? copy.codeHint : copy.signInHint}</p>
    </div>
    <form className="cd-grant-form" onSubmit={submit}>
      <fieldset disabled={command.busy}>
        {challenge ? <Field label={copy.verificationCode}>
          <input ref={codeInput} name="code" autoComplete="one-time-code" inputMode="numeric" dir="ltr"
            minLength={6} maxLength={16} required spellCheck={false} />
        </Field> : <>
          <Field label={copy.email}>
            <input name="email" type="email" autoComplete="username" maxLength={254} required dir="ltr" spellCheck={false} />
          </Field>
          <Field label={copy.password}>
            <Password name="password" maxLength={128} required showLabel={copy.showPassword} hideLabel={copy.hidePassword} />
          </Field>
        </>}
      </fieldset>
      <WorkplaceProblem error={command.error} login />
      <div className="cd-grant-actions">
        {challenge && <Button variant="secondary" disabled={command.busy} onClick={() => {
          command.reset();
          setChallenge("");
        }}>{copy.cancel}</Button>}
        <Button type="submit" busy={command.busy} busyLabel={copy.working}>{challenge ? copy.verify : copy.signIn}</Button>
      </div>
    </form>
  </section>;
}
