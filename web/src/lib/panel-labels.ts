// Single source of truth for the panel display-name keys, shared by the
// api-docs and data-health views (B1 merge: the union + map used to exist as
// byte-identical duplicates in both view files).
//
// Literal-keyed so the strict `t(key)` union accepts the dynamic panel keys
// (template literals won't typecheck — same pattern as model-health-view).
export type PanelLabelKey =
  | "datahealth.panel.metrics"
  | "datahealth.panel.picks"
  | "datahealth.panel.shorts"
  | "datahealth.panel.picks_meta"
  | "datahealth.panel.sector_breakdown"
  | "datahealth.panel.picks_backtest"
  | "datahealth.panel.ic_monthly"
  | "datahealth.panel.pick_conviction"
  | "datahealth.panel.model_health"
  | "datahealth.panel.calibration_reliability"
  | "datahealth.panel.power_floor"
  | "datahealth.panel.sigma_survey"
  | "datahealth.panel.bps_sweep"
  | "datahealth.panel.evidence"
  | "datahealth.panel.stock_universe"
  | "datahealth.panel.themes"
  | "datahealth.panel.theme_signals"
  | "datahealth.panel.market_context"
  | "datahealth.panel.macro_drivers"
  | "datahealth.panel.taco"
  | "datahealth.panel.form4"
  | "datahealth.panel.reddit"
  | "datahealth.panel.headline_provenance"
  | "datahealth.panel.ledger_audit"
  | "datahealth.panel.cot"
  | "datahealth.panel.smart_money";

export const PANEL_LABELS: Record<string, PanelLabelKey> = {
  metrics: "datahealth.panel.metrics",
  picks: "datahealth.panel.picks",
  shorts: "datahealth.panel.shorts",
  picks_meta: "datahealth.panel.picks_meta",
  sector_breakdown: "datahealth.panel.sector_breakdown",
  picks_backtest: "datahealth.panel.picks_backtest",
  ic_monthly: "datahealth.panel.ic_monthly",
  pick_conviction: "datahealth.panel.pick_conviction",
  model_health: "datahealth.panel.model_health",
  calibration_reliability: "datahealth.panel.calibration_reliability",
  power_floor: "datahealth.panel.power_floor",
  sigma_survey: "datahealth.panel.sigma_survey",
  bps_sweep: "datahealth.panel.bps_sweep",
  evidence: "datahealth.panel.evidence",
  stock_universe: "datahealth.panel.stock_universe",
  themes: "datahealth.panel.themes",
  theme_signals: "datahealth.panel.theme_signals",
  market_context: "datahealth.panel.market_context",
  macro_drivers: "datahealth.panel.macro_drivers",
  taco: "datahealth.panel.taco",
  form4: "datahealth.panel.form4",
  reddit: "datahealth.panel.reddit",
  headline_provenance: "datahealth.panel.headline_provenance",
  ledger_audit: "datahealth.panel.ledger_audit",
  cot: "datahealth.panel.cot",
  smart_money: "datahealth.panel.smart_money",
};
