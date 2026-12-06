import { isDemo } from "../api";

export function DemoBanner() {
  if (!isDemo) return null;
  return (
    <div className="demo-notice" role="note">
      <p>
        <strong>Demonstration data.</strong> No application has been analysed.
        Every result is an example.
      </p>
    </div>
  );
}
export function DemoTag() {
  return isDemo ? <span className="demo-tag">Demo data</span> : null;
}
