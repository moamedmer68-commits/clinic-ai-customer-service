import { createRoot } from "react-dom/client";
import { onCLS, onINP, onLCP } from "web-vitals";
import ShellGallery from "../src/ui/fixtures/ShellGallery";

const metrics: Record<string, number> = {};
Object.assign(window, { shellVitals: metrics });
const report = ({ name, value }: { name: string; value: number }) => { metrics[name] = value; };
onLCP(report, { reportAllChanges: true });
onINP(report, { reportAllChanges: true });
onCLS(report, { reportAllChanges: true });
createRoot(document.getElementById("root")!).render(<ShellGallery />);
