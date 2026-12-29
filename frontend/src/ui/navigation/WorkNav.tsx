import { Building2, Clock3 } from "lucide-react";
import { branches, type Branch } from "../fixtures/state";
import { useLocale } from "../locale/LocaleProvider";

export function WorkNav({ branch, onBranch }: { branch: Branch; onBranch: (branch: Branch) => void }) {
  const { t } = useLocale();
  return <div className="cd-work-nav">
    <label><Building2 size={17} aria-hidden="true" />{t.branch}
      <select value={branch} onChange={(event) => onBranch(event.target.value as Branch)}>
        {Object.entries(branches).map(([id, value]) => <option key={id} value={id}>{t[value.label]}</option>)}
      </select>
    </label>
    <span><Clock3 size={16} aria-hidden="true" />{t.shift}</span>
  </div>;
}
