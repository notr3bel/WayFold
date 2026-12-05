import { ArrowDown, Lock, ShieldCheck } from "lucide-react";

const CONVENTIONAL_STEPS = [
  "Find Page",
  "Set Filters",
  "Inspect Rows",
  "Cross-Check",
  "Build Output",
];

export function FoldVisualization() {
  return (
    <figure
      aria-labelledby="fold-diagram-title"
      aria-describedby="fold-diagram-desc"
      className="rounded-[12px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-4 sm:p-5"
    >
      <div className="mb-3.5 flex flex-wrap items-center justify-between gap-2 border-b border-[var(--wf-border)] pb-3">
        <div>
          <p className="font-mono text-[11px] font-medium uppercase tracking-[0.12em] text-[var(--wf-primary)]">
            Conceptual Engine Representation
          </p>
          <h2
            id="fold-diagram-title"
            className="mt-0.5 font-heading text-base font-semibold text-[var(--wf-text)] sm:text-lg"
          >
            The Fold: From Multi-Page Navigation to Authorized Execution
          </h2>
        </div>
        <span className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2.5 py-1 font-mono text-[11px] text-[var(--wf-text-secondary)]">
          Authorization Before Execution
        </span>
      </div>

      <p id="fold-diagram-desc" className="sr-only">
        Conceptual architecture diagram showing a human objective entering from the left,
        conventional multi-page navigation paths folding at a copper axis into compilation
        and planning, passing through a server-side policy and authorization gate where
        required human approval is enforced before protected mutations, branching into
        independent parallel permitted actions, and producing a verified adaptive workspace
        outcome.
      </p>

      {/* Desktop & Tablet Horizontal Architectural SVG */}
      <div className="hidden overflow-hidden rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-3 md:block">
        <svg
          viewBox="0 0 980 350"
          role="img"
          aria-label="Conceptual diagram of Wayfold folding sprawling navigation paths into compile and plan, policy authorization gate, independent parallel permitted actions, and a verified outcome"
          className="h-auto w-full select-none"
        >
          <defs>
            <pattern
              id="wf-fold-grid"
              width="24"
              height="24"
              patternUnits="userSpaceOnUse"
            >
              <path
                d="M 24 0 L 0 0 0 24"
                fill="none"
                stroke="var(--wf-border)"
                strokeWidth="0.7"
                opacity="0.55"
              />
            </pattern>
            <marker
              id="wf-arrow-petrol"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="var(--wf-primary)" />
            </marker>
            <marker
              id="wf-arrow-teal"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="5"
              markerHeight="5"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="var(--wf-secondary)" />
            </marker>
          </defs>

          <rect width="980" height="350" fill="url(#wf-fold-grid)" />

          {/* Zone Labels */}
          <text
            x="22"
            y="26"
            fill="var(--wf-text-muted)"
            fontSize="9.5"
            fontFamily="var(--font-mono)"
            letterSpacing="1.1"
          >
            01 · HUMAN OBJECTIVE
          </text>
          <text
            x="266"
            y="26"
            textAnchor="middle"
            fill="var(--wf-text-muted)"
            fontSize="9.5"
            fontFamily="var(--font-mono)"
            letterSpacing="1.1"
          >
            CONVENTIONAL NAVIGATION
          </text>
          <text
            x="374"
            y="26"
            textAnchor="middle"
            fill="var(--wf-accent)"
            fontSize="9.5"
            fontFamily="var(--font-mono)"
            fontWeight="600"
            letterSpacing="1.1"
          >
            THE FOLD
          </text>
          <text
            x="584"
            y="26"
            textAnchor="middle"
            fill="var(--wf-text-muted)"
            fontSize="9.5"
            fontFamily="var(--font-mono)"
            letterSpacing="1.1"
          >
            PLAN → AUTHORIZE → PERMITTED ACTIONS
          </text>
          <text
            x="894"
            y="26"
            textAnchor="middle"
            fill="var(--wf-success)"
            fontSize="9.5"
            fontFamily="var(--font-mono)"
            fontWeight="600"
            letterSpacing="1.1"
          >
            VERIFIED OUTCOME
          </text>

          {/* Subtle Unfolded Conventional Navigation Graph */}
          <g fill="none" stroke="var(--wf-border-strong)" strokeWidth="1.4" strokeDasharray="4 4">
            <path d="M 152 175 C 188 175, 198 76, 224 76 L 310 76 C 340 76, 350 175, 374 175" />
            <path d="M 152 175 C 188 175, 200 125, 224 125 L 310 125 C 340 125, 350 175, 374 175" />
            <path d="M 152 175 L 374 175" />
            <path d="M 152 175 C 188 175, 200 225, 224 225 L 310 225 C 340 225, 350 175, 374 175" />
            <path d="M 152 175 C 188 175, 198 274, 224 274 L 310 274 C 340 274, 350 175, 374 175" />
          </g>

          {/* Conventional Navigation Nodes */}
          {[
            { y: 62, label: "Find Page" },
            { y: 111, label: "Set Filters" },
            { y: 161, label: "Inspect Rows" },
            { y: 211, label: "Cross-Check" },
            { y: 260, label: "Build Output" },
          ].map((node) => (
            <g key={node.label}>
              <rect
                x="220"
                y={node.y}
                width="92"
                height="28"
                rx="6"
                fill="var(--wf-surface)"
                stroke="var(--wf-border)"
                strokeWidth="1"
              />
              <text
                x="266"
                y={node.y + 18}
                textAnchor="middle"
                fill="var(--wf-text-muted)"
                fontSize="10.5"
                fontFamily="var(--font-sans)"
              >
                {node.label}
              </text>
            </g>
          ))}

          {/* Copper Fold Axis */}
          <line
            x1="374"
            y1="46"
            x2="374"
            y2="314"
            stroke="var(--wf-accent)"
            strokeWidth="1.5"
            strokeDasharray="6 4"
            opacity="0.85"
          />
          <circle cx="374" cy="175" r="7" fill="var(--wf-accent)" />
          <circle cx="374" cy="175" r="13" fill="none" stroke="var(--wf-accent)" strokeWidth="1.2" opacity="0.45" />

          {/* Fold -> Compile & Plan */}
          <path
            d="M 381 175 L 418 175"
            fill="none"
            stroke="var(--wf-primary)"
            strokeWidth="2.5"
            markerEnd="url(#wf-arrow-petrol)"
          />

          {/* Compile & Plan -> Policy / Authorization Gate */}
          <path
            d="M 520 175 L 552 175"
            fill="none"
            stroke="var(--wf-primary)"
            strokeWidth="2.5"
            markerEnd="url(#wf-arrow-petrol)"
          />

          {/* Policy Gate -> Independent Parallel Permitted Actions */}
          <path
            d="M 664 175 C 682 175, 684 116, 704 116"
            fill="none"
            stroke="var(--wf-secondary)"
            strokeWidth="2"
            markerEnd="url(#wf-arrow-teal)"
          />
          <path
            d="M 664 175 C 682 175, 684 234, 704 234"
            fill="none"
            stroke="var(--wf-secondary)"
            strokeWidth="2"
            markerEnd="url(#wf-arrow-teal)"
          />

          {/* Subtle flow overlay on folded execution spine */}
          <path
            d="M 381 175 L 418 175 M 520 175 L 552 175 M 664 175 C 682 175, 684 116, 704 116 M 664 175 C 682 175, 684 234, 704 234"
            fill="none"
            stroke="var(--wf-accent)"
            strokeWidth="2"
            strokeDasharray="6 10"
            className="wf-fold-flow"
            opacity="0.7"
          />

          {/* Permitted Actions -> Verified Outcome */}
          <path
            d="M 808 116 C 824 116, 824 175, 834 175"
            fill="none"
            stroke="var(--wf-primary)"
            strokeWidth="2"
          />
          <path
            d="M 808 234 C 824 234, 824 175, 834 175"
            fill="none"
            stroke="var(--wf-primary)"
            strokeWidth="2"
          />
          <path
            d="M 830 175 L 836 175"
            fill="none"
            stroke="var(--wf-primary)"
            strokeWidth="2.5"
            markerEnd="url(#wf-arrow-petrol)"
          />

          {/* Node 1: Human Objective */}
          <rect
            x="22"
            y="137"
            width="130"
            height="76"
            rx="8"
            fill="var(--wf-surface)"
            stroke="var(--wf-primary)"
            strokeWidth="1.75"
          />
          <text
            x="87"
            y="163"
            textAnchor="middle"
            fill="var(--wf-primary)"
            fontSize="11.5"
            fontWeight="700"
            fontFamily="var(--font-heading)"
          >
            Human Objective
          </text>
          <text
            x="87"
            y="183"
            textAnchor="middle"
            fill="var(--wf-text-secondary)"
            fontSize="9.5"
            fontFamily="var(--font-mono)"
          >
            Natural-language
          </text>
          <text
            x="87"
            y="198"
            textAnchor="middle"
            fill="var(--wf-text-secondary)"
            fontSize="9.5"
            fontFamily="var(--font-mono)"
          >
            operational goal
          </text>

          {/* Node 2: Compile & Plan */}
          <rect
            x="422"
            y="141"
            width="98"
            height="68"
            rx="8"
            fill="var(--wf-surface)"
            stroke="var(--wf-primary)"
            strokeWidth="1.5"
          />
          <text
            x="471"
            y="166"
            textAnchor="middle"
            fill="var(--wf-text)"
            fontSize="11"
            fontWeight="700"
            fontFamily="var(--font-heading)"
          >
            Compile &amp; Plan
          </text>
          <text
            x="471"
            y="184"
            textAnchor="middle"
            fill="var(--wf-text-muted)"
            fontSize="9.5"
            fontFamily="var(--font-mono)"
          >
            Typed Intent +
          </text>
          <text
            x="471"
            y="198"
            textAnchor="middle"
            fill="var(--wf-text-muted)"
            fontSize="9.5"
            fontFamily="var(--font-mono)"
          >
            Digest DAG
          </text>

          {/* Node 3: Policy / Authorization Gate (BEFORE execution) */}
          <rect
            x="556"
            y="137"
            width="108"
            height="76"
            rx="8"
            fill="var(--wf-surface-muted)"
            stroke="var(--wf-accent)"
            strokeWidth="1.75"
          />
          <text
            x="610"
            y="161"
            textAnchor="middle"
            fill="var(--wf-primary)"
            fontSize="10.5"
            fontWeight="700"
            fontFamily="var(--font-heading)"
          >
            Policy Gate
          </text>
          <text
            x="610"
            y="179"
            textAnchor="middle"
            fill="var(--wf-text)"
            fontSize="9"
            fontFamily="var(--font-mono)"
          >
            Server RBAC +
          </text>
          <text
            x="610"
            y="193"
            textAnchor="middle"
            fill="var(--wf-text)"
            fontSize="9"
            fontFamily="var(--font-mono)"
          >
            Mutation Approval
          </text>

          {/* Node 4A: Independent Permitted Action */}
          <rect
            x="708"
            y="88"
            width="100"
            height="56"
            rx="8"
            fill="var(--wf-surface)"
            stroke="var(--wf-secondary)"
            strokeWidth="1.5"
          />
          <text
            x="758"
            y="111"
            textAnchor="middle"
            fill="var(--wf-text)"
            fontSize="10.5"
            fontWeight="600"
            fontFamily="var(--font-heading)"
          >
            Permitted Action A
          </text>
          <text
            x="758"
            y="128"
            textAnchor="middle"
            fill="var(--wf-text-muted)"
            fontSize="9"
            fontFamily="var(--font-mono)"
          >
            independent read
          </text>

          {/* Node 4B: Independent Permitted Action */}
          <rect
            x="708"
            y="206"
            width="100"
            height="56"
            rx="8"
            fill="var(--wf-surface)"
            stroke="var(--wf-secondary)"
            strokeWidth="1.5"
          />
          <text
            x="758"
            y="229"
            textAnchor="middle"
            fill="var(--wf-text)"
            fontSize="10.5"
            fontWeight="600"
            fontFamily="var(--font-heading)"
          >
            Permitted Action B
          </text>
          <text
            x="758"
            y="246"
            textAnchor="middle"
            fill="var(--wf-text-muted)"
            fontSize="9"
            fontFamily="var(--font-mono)"
          >
            independent read
          </text>

          {/* Node 5: Verified Outcome */}
          <rect
            x="840"
            y="137"
            width="120"
            height="76"
            rx="8"
            fill="var(--wf-primary)"
            stroke="var(--wf-primary)"
            strokeWidth="1.75"
          />
          <text
            x="900"
            y="163"
            textAnchor="middle"
            fill="var(--wf-text-inverse)"
            fontSize="11.5"
            fontWeight="700"
            fontFamily="var(--font-heading)"
          >
            Verified Outcome
          </text>
          <text
            x="900"
            y="183"
            textAnchor="middle"
            fill="var(--wf-text-inverse)"
            opacity="0.9"
            fontSize="9.5"
            fontFamily="var(--font-mono)"
          >
            Adaptive Workspace
          </text>
          <text
            x="900"
            y="198"
            textAnchor="middle"
            fill="var(--wf-text-inverse)"
            opacity="0.9"
            fontSize="9.5"
            fontFamily="var(--font-mono)"
          >
            + Audit Evidence
          </text>
        </svg>
      </div>

      {/* Mobile Vertical Representation (< 768px) */}
      <div
        className="space-y-3 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-3.5 md:hidden"
        aria-label="Mobile vertical representation of The Fold execution pipeline"
      >
        <div className="rounded-[8px] border border-[var(--wf-primary)] bg-[var(--wf-surface)] p-3">
          <p className="font-mono text-[11px] font-semibold text-[var(--wf-primary)]">
            01 · HUMAN OBJECTIVE
          </p>
          <p className="mt-1 text-sm font-semibold text-[var(--wf-text)]">
            Express operational goal in natural language
          </p>
        </div>

        <div className="rounded-[8px] border border-dashed border-[var(--wf-border-strong)] bg-[var(--wf-surface)]/70 p-3">
          <p className="font-mono text-[11px] text-[var(--wf-text-muted)]">
            CONVENTIONAL NAVIGATION FOLDED
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {CONVENTIONAL_STEPS.map((step) => (
              <span
                key={step}
                className="rounded-[5px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2 py-0.5 text-xs text-[var(--wf-text-secondary)]"
              >
                {step}
              </span>
            ))}
          </div>
        </div>

        <div className="flex items-center justify-center gap-2 py-0.5 text-[var(--wf-primary)]">
          <span className="h-2.5 w-2.5 rounded-full bg-[var(--wf-accent)]" aria-hidden="true" />
          <span className="font-mono text-[11px] font-semibold uppercase tracking-wider">
            The Fold
          </span>
          <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
        </div>

        <div className="rounded-[8px] border border-[var(--wf-primary)]/40 bg-[var(--wf-surface)] p-3">
          <p className="font-mono text-[11px] font-semibold text-[var(--wf-primary)]">
            02 · COMPILE &amp; PLAN
          </p>
          <p className="mt-1 text-xs leading-relaxed text-[var(--wf-text-secondary)]">
            Structured intent compilation and deterministic DAG bound by SHA-256 plan digest.
          </p>
        </div>

        <div className="rounded-[8px] border border-[var(--wf-accent)] bg-[var(--wf-surface-muted)] p-3">
          <div className="flex items-center gap-1.5">
            <Lock className="h-3.5 w-3.5 text-[var(--wf-primary)]" aria-hidden="true" />
            <p className="font-mono text-[11px] font-semibold text-[var(--wf-primary)]">
              03 · POLICY &amp; AUTHORIZATION GATE
            </p>
          </div>
          <p className="mt-1 text-xs leading-relaxed text-[var(--wf-text)]">
            Server-side RBAC check and required human approval before protected mutations execute.
          </p>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div className="rounded-[8px] border border-[var(--wf-secondary)] bg-[var(--wf-surface)] p-2.5">
            <p className="font-mono text-[10px] font-semibold text-[var(--wf-primary)]">
              PERMITTED ACTION A
            </p>
            <p className="mt-0.5 text-xs text-[var(--wf-text-secondary)]">Independent read</p>
          </div>
          <div className="rounded-[8px] border border-[var(--wf-secondary)] bg-[var(--wf-surface)] p-2.5">
            <p className="font-mono text-[10px] font-semibold text-[var(--wf-primary)]">
              PERMITTED ACTION B
            </p>
            <p className="mt-0.5 text-xs text-[var(--wf-text-secondary)]">Independent read</p>
          </div>
        </div>

        <div className="rounded-[8px] bg-[var(--wf-primary)] p-3 text-[var(--wf-text-inverse)]">
          <div className="flex items-center gap-1.5">
            <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            <p className="font-mono text-[11px] font-semibold">04 · VERIFIED OUTCOME</p>
          </div>
          <p className="mt-1 text-xs opacity-90">
            Adaptive workspace composed from verified artifacts with append-only audit evidence.
          </p>
        </div>
      </div>

      <figcaption className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--wf-text-muted)]">
        <span>
          Conceptual illustration of how Wayfold folds multi-screen navigation into an
          authorized execution DAG. Required human approval is enforced before protected
          mutations, and execution remains subject to server-side authorization.
        </span>
        <span className="font-mono text-[11px] text-[var(--wf-text-secondary)]">
          Conceptual representation · No simulated execution
        </span>
      </figcaption>
    </figure>
  );
}
