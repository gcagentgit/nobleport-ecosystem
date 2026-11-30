// Stub standing in for the unsupplied dashboard: echoes the props it receives.
export default function SolanaComplianceDashboard(props) {
  return <div data-testid="dashboard" data-props={JSON.stringify(props)}>
    <button>Connect Wallet</button><button>View holdings</button>
  </div>;
}
