import SolanaComplianceDashboard from "../components/SolanaComplianceDashboard.jsx";
import "../styles.css";

/** Drop-in NobleHub route component. Mount at /governance/solana-compliance. */
export default function NobleHubSolanaCompliance() {
  return <SolanaComplianceDashboard embedded title="Solana RWA Compliance" />;
}
