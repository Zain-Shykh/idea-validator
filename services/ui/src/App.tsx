import { useCallback, useMemo, useState, type FormEvent } from "react";
import { errorText, gateway, GatewayError, type Gateway } from "./api";
import { History } from "./History";
import { Ops } from "./Ops";
import { Profile } from "./Profile";
import { useRun } from "./useRun";
import { Workflows, type ActiveRun } from "./Workflows";

const TOKEN = "ideaval.session";
const ACTIVE = "ideaval.active-run";
const TITLE = "ideaval.active-title";
type Page = "Workflows" | "Profile" | "History" | "Operations";

function Login({ api, onToken }: { api: Gateway; onToken: (token: string) => void }) {
  const [registering, setRegistering] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const credentials = { email: String(data.get("email")).trim(), password: String(data.get("password")) };
    setBusy(true);
    setError("");
    try {
      if (registering) {
        await api.register(credentials);
        setRegistering(false);
      }
      onToken((await api.login(credentials)).access_token);
    } catch (err) {
      setError(registering && err instanceof GatewayError && err.status === 409
        ? "An account with this email already exists." : errorText(err));
    } finally {
      setBusy(false);
    }
  }

  return <main className="entry">
    <header><p className="wordmark">Idea Validator</p><h1>{registering ? "Create an account" : "Sign in"}</h1>
      <p className="muted">Evaluate your project ideas and keep track of the evidence.</p></header>
    <form className="panel" onSubmit={submit}>
      <label>Email <input required type="email" name="email" autoComplete="username" maxLength={254} /></label>
      <label>Password <input required type="password" name="password" minLength={8} maxLength={128}
        autoComplete={registering ? "new-password" : "current-password"} /></label>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="actions">
        <button disabled={busy}>{registering ? "Create account" : "Sign in"}</button>
        <button type="button" className="secondary" disabled={busy} onClick={() => {
          setError("");
          setRegistering((value) => !value);
        }}>{registering ? "Use an existing account" : "Create an account"}</button>
      </div>
    </form>
  </main>;
}

function Workspace({ api, logout }: { api: Gateway; logout: () => void }) {
  const [page, setPage] = useState<Page>(() =>
    sessionStorage.getItem(ACTIVE) ? "Workflows" : "Profile");
  const [active, setActive] = useState<ActiveRun | undefined>(() => {
    const id = sessionStorage.getItem(ACTIVE);
    return id ? { id, title: sessionStorage.getItem(TITLE) ?? undefined } : undefined;
  });
  const [profileSaved, setProfileSaved] = useState(false);
  const activity = useRun(api, active?.id);

  function watch(run: ActiveRun) {
    if (!run.id) {
      sessionStorage.removeItem(ACTIVE);
      setActive(undefined);
      return;
    }
    sessionStorage.setItem(ACTIVE, run.id);
    if (run.title) sessionStorage.setItem(TITLE, run.title);
    else sessionStorage.removeItem(TITLE);
    setActive(run);
    setPage("Workflows");
  }

  return <>
    <header className="app-header">
      <div><p className="wordmark">Idea Validator</p></div>
      <nav aria-label="Main navigation">{(["Workflows", "Profile", "History", "Operations"] as const).map((item) =>
        <button type="button" aria-current={page === item ? "page" : undefined}
          onClick={() => setPage(item)} key={item}>{item}</button>)}</nav>
      <button type="button" className="secondary" onClick={logout}>Sign out</button>
    </header>
    <main id="workspace" className="workspace">
      <h1>{page === "Workflows" ? "Idea workspace" : page}</h1>
      {page === "Profile" && <>
        <Profile api={api} onSaved={() => setProfileSaved(true)} />
        {profileSaved && <button className="secondary" onClick={() => setPage("Workflows")}>Go to workflows</button>}
      </>}
      <div hidden={page !== "Workflows"}><Workflows api={api} active={active} activity={activity} onRun={watch} /></div>
      {page === "History" && <History api={api} onRun={(id) => watch({ id })} />}
      {page === "Operations" && <Ops api={api} />}
    </main>
  </>;
}

export function App({ apiBase }: { apiBase: string }) {
  const [token, setToken] = useState<string | null>(() => sessionStorage.getItem(TOKEN));
  const anonymous = useMemo(() => gateway(apiBase), [apiBase]);
  const logout = useCallback(() => {
    sessionStorage.removeItem(TOKEN);
    sessionStorage.removeItem(ACTIVE);
    sessionStorage.removeItem(TITLE);
    setToken(null);
  }, []);
  const authenticated = useMemo(
    () => token ? gateway(apiBase, token, logout) : undefined, [apiBase, token, logout],
  );

  return authenticated ? <Workspace api={authenticated} logout={logout} /> :
    <Login api={anonymous} onToken={(next) => {
      sessionStorage.setItem(TOKEN, next);
      setToken(next);
    }} />;
}
