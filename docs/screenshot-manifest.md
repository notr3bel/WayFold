# Wayfold Screenshot Manifest & Gallery

This manifest tracks all **18** curated screenshots for **Wayfold Operations OS** under `docs/screenshots/`. Every asset has been visually inspected for complete data loading, chart rendering, readable typography, zero horizontal overflow, and zero exposed secrets.

- **Owner-provided hosted screenshots:** Captured from `https://wayfold-sable.vercel.app` using synthetic `spectov-evaluator` data (`landing-the-fold.png`, `intent-canvas-admin.png`).
- **Deterministic Mode A screenshots:** Captured against the final frozen build (`e2e_test_server.py` + isolated `next start`) with synthetic Mode A fixtures.

| # | Subject | Filename | Documentation Location | Capture Source | Role | Theme | Dimensions | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | The Fold public landing page | [landing-the-fold.png](screenshots/landing-the-fold.png) | `README.md` (Section D) | Owner-provided hosted screenshot | Unauthenticated | Light | `1900×872` | Available |
| 02 | ADMIN Intent Canvas | [intent-canvas-admin.png](screenshots/intent-canvas-admin.png) | `README.md` (Section D) | Owner-provided hosted screenshot | `ADMIN` | Light | `1902×872` | Available |
| 03 | Overview — Light Theme | [overview-light.png](screenshots/overview-light.png) | Supporting Gallery | Deterministic Mode A screenshot | `ADMIN` | Light | `1920×1080` | Available |
| 04 | Overview — Dark Theme | [overview-dark.png](screenshots/overview-dark.png) | Supporting Gallery | Deterministic Mode A screenshot | `ADMIN` | Dark | `1920×1080` | Available |
| 05 | Workflow Plan and DAG | [intent-plan-preview.png](screenshots/intent-plan-preview.png) | `README.md` (Section D & G) | Deterministic Mode A screenshot | `ADMIN` | Light | `1920×1080` | Available |
| 06 | Failure Investigation Adaptive Workspace | [workspace-failure-investigation.png](screenshots/workspace-failure-investigation.png) | `README.md` (Section D) | Deterministic Mode A screenshot | `ADMIN` | Light | `1920×1080` | Available |
| 07 | Supporting Gateway Events | [gateway-events-evidence.png](screenshots/gateway-events-evidence.png) | Supporting Gallery / `docs/evaluator-guide.md` | Deterministic Mode A screenshot | `ADMIN` | Light | `1920×1080` | Available |
| 08 | Product Comparison | [workspace-product-comparison.png](screenshots/workspace-product-comparison.png) | Supporting Gallery | Deterministic Mode A screenshot | `ADMIN` | Light | `1920×1080` | Available |
| 09 | Contextual Continuation | [contextual-continuation.png](screenshots/contextual-continuation.png) | `README.md` (Section D) | Deterministic Mode A screenshot | `ADMIN` | Light | `1920×1080` | Available |
| 10 | Report Approval | [report-approval-export.png](screenshots/report-approval-export.png) | Supporting Gallery / `docs/evaluator-guide.md` | Deterministic Mode A screenshot | `ADMIN` | Light | `1920×1080` | Available |
| 11 | Completed Report | [workspace-revenue-report.png](screenshots/workspace-revenue-report.png) | Supporting Gallery | Deterministic Mode A screenshot | `ADMIN` | Light | `1920×1080` | Available |
| 12 | VIEWER Intent Canvas | [intent-canvas-viewer.png](screenshots/intent-canvas-viewer.png) | Supporting Gallery | Deterministic Mode A screenshot | `VIEWER` | Light | `1920×1080` | Available |
| 13 | VIEWER Permission Denial | [viewer-permission-denial.png](screenshots/viewer-permission-denial.png) | `README.md` (Section D & I) | Deterministic Mode A screenshot | `VIEWER` | Light | `1920×1080` | Available |
| 14 | Intelligence Studio | [intelligence-studio.png](screenshots/intelligence-studio.png) | Supporting Gallery | Deterministic Mode A screenshot | `ADMIN` | Light | `1920×1080` | Available |
| 15 | Impact Lab | [impact-lab.png](screenshots/impact-lab.png) | `README.md` (Section D & J) | Deterministic Mode A screenshot | `ADMIN` | Light | `1920×1080` | Available |
| 16 | Audit Trail | [audit-trail.png](screenshots/audit-trail.png) | Supporting Gallery | Deterministic Mode A screenshot | `ADMIN` | Light | `1920×1080` | Available |
| 17 | Mobile Intent Canvas | [mobile-intent-canvas.png](screenshots/mobile-intent-canvas.png) | `README.md` (Section D) | Deterministic Mode A screenshot | `ADMIN` | Light | `390×844` | Available |
| 18 | Mobile Overview | [mobile-overview.png](screenshots/mobile-overview.png) | Supporting Gallery | Deterministic Mode A screenshot | `ADMIN` | Light | `390×844` | Available |

---

## Supporting Screenshot Gallery

*The 8 primary showcase screenshots appear in the root [README.md](../README.md#curated-application-screenshots). The remaining 10 supporting views are shown below.*

### Operations Overview (Light & Dark Themes)
| Overview — Light Theme (`1920×1080`, Mode A) | Overview — Dark Theme (`1920×1080`, Mode A) |
| :---: | :---: |
| ![Overview Light Theme](screenshots/overview-light.png) | ![Overview Dark Theme](screenshots/overview-dark.png) |

### Gateway Evidence & Product Comparison
| Supporting Gateway Events (`1920×1080`, Mode A) | Product Comparison Workspace (`1920×1080`, Mode A) |
| :---: | :---: |
| ![Supporting Gateway Events](screenshots/gateway-events-evidence.png) | ![Product Comparison Workspace](screenshots/workspace-product-comparison.png) |

### Human Approval & Revenue Report Export
| Report Approval Gate (`1920×1080`, Mode A) | Completed Report & CSV Export (`1920×1080`, Mode A) |
| :---: | :---: |
| ![Report Approval Gate](screenshots/report-approval-export.png) | ![Completed Report Workspace](screenshots/workspace-revenue-report.png) |

### Role-Aware Canvas, Technical Inspection & Mobile Overview
| VIEWER Intent Canvas (`1920×1080`, Mode A) | Intelligence Studio (`1920×1080`, Mode A) |
| :---: | :---: |
| ![VIEWER Intent Canvas](screenshots/intent-canvas-viewer.png) | ![Intelligence Studio](screenshots/intelligence-studio.png) |

| Audit Trail (`1920×1080`, Mode A) | Mobile Overview (`390×844`, Mode A) |
| :---: | :---: |
| ![Audit Trail](screenshots/audit-trail.png) | ![Mobile Overview](screenshots/mobile-overview.png) |
