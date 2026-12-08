import { useEffect, useState, type FormEvent } from "react";
import { GatewayError, type Gateway, errorText } from "./api";
import type { ProfileUpdate } from "./contracts/ProfileUpdate";
import type { StudentProfile } from "./contracts/StudentProfile";

const words = (data: FormData, name: string) =>
  String(data.get(name)).split(",").map((item) => item.trim()).filter(Boolean);

export function Profile({ api, onSaved }: { api: Gateway; onSaved: () => void }) {
  const [profile, setProfile] = useState<StudentProfile>();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    api.profile(controller.signal).then(setProfile).catch((err: unknown) => {
      if (controller.signal.aborted || (err instanceof GatewayError && err.status === 404)) return;
      setError(errorText(err));
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [api]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const input: ProfileUpdate = {
      skills: words(data, "skills"), interests: words(data, "interests"),
      hours_per_week: Number(data.get("hours")), weeks_available: Number(data.get("weeks")),
      team_size: Number(data.get("team")), compute: data.get("compute") as ProfileUpdate["compute"],
      goal: data.get("goal") as ProfileUpdate["goal"],
    };
    setSaving(true);
    setError("");
    setSaved(false);
    try {
      setProfile(await api.saveProfile(input));
      setSaved(true);
      onSaved();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setSaving(false);
    }
  }

  return <section>
    <h2>Student profile</h2>
    <p className="muted">Your availability and goals inform the feasibility and learning scores.</p>
    {error && <p role="alert" className="error">{error}</p>}
    {loading ? <p role="status">Loading profile…</p> :
      <form onSubmit={submit} className="panel" key={profile?.version}>
        <label>Skills <input name="skills" placeholder="Python, React" defaultValue={profile?.skills.join(", ")} /></label>
        <label>Interests <input name="interests" placeholder="Education, accessibility" defaultValue={profile?.interests.join(", ")} /></label>
        <div className="form-grid">
          <label>Hours per week <input name="hours" type="number" required min={0} max={168} defaultValue={profile?.hours_per_week ?? 10} /></label>
          <label>Weeks available <input name="weeks" type="number" required min={1} defaultValue={profile?.weeks_available ?? 8} /></label>
          <label>Team size <input name="team" type="number" required min={1} defaultValue={profile?.team_size ?? 1} /></label>
        </div>
        <div className="form-grid">
          <label>Compute <select name="compute" defaultValue={profile?.compute ?? "laptop"}>
            <option value="laptop">Laptop</option><option value="free_gpu">Free cloud</option>
            <option value="paid">Paid cloud</option>
          </select></label>
          <label>Goal <select name="goal" defaultValue={profile?.goal ?? "course_project"}>
            <option value="course_project">Course project</option><option value="portfolio">Portfolio</option>
            <option value="startup">Startup</option>
          </select></label>
        </div>
        <div className="actions"><button disabled={saving}>Save profile</button>
          {saved && <span role="status">Saved as version {profile?.version}.</span>}
          {!saved && profile && <span className="muted">Version {profile.version}</span>}
        </div>
      </form>}
  </section>;
}
