import SolanaComplianceDashboard from "../components/SolanaComplianceDashboard.jsx";
import "../styles.css";

/**
 * NobleHub route — Solana RWA Compliance, SIMULATION ONLY.
 * Mount at /governance/solana-compliance.
 *
 * Tokenized real-world assets fall under the RED launch gate
 * (tokenized_fractional_ownership), so this page never runs live:
 *   - the dashboard is forced into simulation mode with mock data,
 *   - wallet connection and transactions are switched off,
 *   - any control that would connect, sign, buy, sell, mint, transfer or swap
 *     is blocked here, even if the dashboard ignores the props above,
 *   - a banner outside the dashboard states all of this on every render.
 * There is no live mode and no switch to turn one on.
 */

export const SIMULATION_ONLY = true;

export const SIMULATION_NOTICE =
  "Simulation only. Illustrative data, not live on-chain records. No wallet " +
  "connection, no transactions, and nothing on this page is an offer to buy or " +
  "sell any asset or security. Tokenized-asset features remain closed pending " +
  "licensed legal review.";

const BLOCKED_ACTIONS =
  /\b(connect(\s+wallet)?|wallet|sign|approve|send|buy|sell|mint|burn|transfer|swap|purchase|invest|stake|redeem|withdraw|deposit|submit\s+transaction|execute)\b/i;

/** True when a control's label or data-action names a blocked live action. */
export function isBlockedControl(label = "", dataAction = "") {
  return BLOCKED_ACTIONS.test(String(label)) || BLOCKED_ACTIONS.test(String(dataAction));
}

function blockLiveActions(event) {
  const el = event.target?.closest?.("button, a, [role='button'], input[type='submit']");
  if (!el) return;
  if (isBlockedControl(el.textContent || el.value || "", el.getAttribute?.("data-action") || "")) {
    event.preventDefault();
    event.stopPropagation();
  }
}

export default function NobleHubSolanaCompliance() {
  return (
    <section
      data-simulation="true"
      aria-label="Solana RWA Compliance (simulation)"
      onClickCapture={blockLiveActions}
      onSubmitCapture={(e) => { e.preventDefault(); e.stopPropagation(); }}
    >
      <div
        role="status"
        data-testid="simulation-banner"
        style={{
          border: "2px solid #b45309",
          background: "#fffbeb",
          color: "#78350f",
          padding: "12px 16px",
          borderRadius: 8,
          marginBottom: 16,
          fontWeight: 600,
        }}
      >
        SIMULATION — {SIMULATION_NOTICE}
      </div>
      <SolanaComplianceDashboard
        embedded
        title="Solana RWA Compliance (Simulation)"
        mode="simulation"
        simulation
        readOnly
        dataSource="mock"
        allowWallet={false}
        allowTransactions={false}
      />
    </section>
  );
}
