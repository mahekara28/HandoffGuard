const EXPLAINER = {
  "title": "HandoffGuard",
  "topic": "Evidence before an agent handoff",
  "scope": "Prototype walkthrough. Synthetic example; real offline release checks. Gemini inference requires credentials. GCP services are a configurable deployment architecture, not a claimed live deployment. Animation timing is illustrative.",
  "types": {
    "actor": "AGENT / REVIEWER",
    "process": "COMPUTE",
    "state": "PERSISTED STATE",
    "boundary": "CONTROL GATE"
  },
  "sources": {
    "code": {
      "title": "HandoffGuard source at f47f0dd",
      "url": "https://github.com/mahekara28/HandoffGuard/tree/f47f0dd",
      "note": "Review, quote validation, revisions and release policy."
    },
    "deploy": {
      "title": "Deployment guide",
      "url": "https://github.com/mahekara28/HandoffGuard/blob/main/docs/DEPLOY.md",
      "note": "Cloud Run, Gemini, Firestore and optional cloud integrations."
    }
  },
  "chapters": [
    {
      "id": "drift",
      "short": "The problem",
      "title": "One changed verb can change the task.",
      "description": "A receiving agent acts on the handoff. A dropped constraint can turn a plausible plan into the wrong action.",
      "takeaway": "Check the meaning before passing control.",
      "steps": [
        "The source requires keeping the deprecated API alias.",
        "The outgoing handoff instead asks to remove that same alias.",
        "The proposed handoff must be held for review."
      ],
      "nodes": [
        {
          "id": "source",
          "x": 45,
          "y": 120,
          "w": 235,
          "h": 125,
          "title": "Source instruction",
          "subtitle": "KEEP THE API ALIAS",
          "type": "actor",
          "step": 0,
          "detail": "Synthetic example: Keep the deprecated API alias."
        },
        {
          "id": "handoff",
          "x": 380,
          "y": 120,
          "w": 235,
          "h": 125,
          "title": "Proposed handoff",
          "subtitle": "REMOVE THE API ALIAS",
          "type": "actor",
          "step": 1,
          "detail": "Synthetic example: Remove the deprecated API alias."
        },
        {
          "id": "gate",
          "x": 710,
          "y": 320,
          "w": 235,
          "h": 125,
          "title": "Release held",
          "subtitle": "REVIEW REQUIRED",
          "type": "boundary",
          "step": 2,
          "detail": "A proposed packet is not automatically released."
        }
      ],
      "edges": [
        {
          "from": "source",
          "to": "handoff",
          "step": 1,
          "flow": [
            1
          ],
          "label": "COMPARE",
          "type": "actor"
        },
        {
          "from": "handoff",
          "to": "gate",
          "step": 2,
          "flow": [
            2
          ],
          "label": "HOLD",
          "type": "boundary"
        }
      ],
      "sources": [
        "code",
        "deploy"
      ],
      "notes": "<p>A receiving agent acts on the handoff. A dropped constraint can turn a plausible plan into the wrong action. Check the meaning before passing control.</p><p>Follow each numbered beat from left to right. The keep/remove example is synthetic. Animation timing is illustrative and does not represent model latency. Gemini inference and cloud services need credentials and deployment; the offline release check does not call a model.</p>"
    },
    {
      "id": "review",
      "short": "Gemini review",
      "title": "A finding needs evidence.",
      "description": "The configured Gemini model compares current instructions and returns structured findings. Local checks validate exact quotes before they can support a review.",
      "takeaway": "A model recommendation is evidence for a reviewer, not permission to execute.",
      "steps": [
        "Local checks reject recognized secrets and instruction overrides.",
        "Gemini compares the source and proposed handoff.",
        "Quoted evidence is checked against the original text.",
        "The reviewer sees the finding and chooses what happens next."
      ],
      "nodes": [
        {
          "id": "preflight",
          "x": 40,
          "y": 100,
          "w": 235,
          "h": 125,
          "title": "Local preflight",
          "subtitle": "SENSITIVE INPUT CHECK",
          "type": "boundary",
          "step": 0,
          "detail": "Pattern checks reduce exposure; they are not an exhaustive security detector."
        },
        {
          "id": "gemini",
          "x": 370,
          "y": 100,
          "w": 235,
          "h": 125,
          "title": "Gemini",
          "subtitle": "STRUCTURED FINDINGS",
          "type": "process",
          "step": 1,
          "detail": "Requires configured Gemini Developer API or enterprise/Vertex access."
        },
        {
          "id": "quotes",
          "x": 700,
          "y": 100,
          "w": 235,
          "h": 125,
          "title": "Evidence check",
          "subtitle": "EXACT SUBSTRINGS",
          "type": "process",
          "step": 2,
          "detail": "Invalid or unsupported quotes cannot establish a verified finding."
        },
        {
          "id": "human",
          "x": 370,
          "y": 350,
          "w": 235,
          "h": 125,
          "title": "Human reviewer",
          "subtitle": "APPROVE / REJECT / CLARIFY",
          "type": "actor",
          "step": 3,
          "detail": "Approval is the default required release gate."
        }
      ],
      "edges": [
        {
          "from": "preflight",
          "to": "gemini",
          "step": 1,
          "flow": [
            1
          ],
          "label": "SAFE INPUT",
          "type": "process"
        },
        {
          "from": "gemini",
          "to": "quotes",
          "step": 2,
          "flow": [
            2
          ],
          "label": "FINDINGS",
          "type": "process"
        },
        {
          "from": "quotes",
          "to": "human",
          "step": 3,
          "flow": [
            3
          ],
          "label": "CITED REPORT",
          "type": "process"
        }
      ],
      "sources": [
        "code",
        "deploy"
      ],
      "notes": "<p>The configured Gemini model compares current instructions and returns structured findings. Local checks validate exact quotes before they can support a review. A model recommendation is evidence for a reviewer, not permission to execute.</p><p>Follow each numbered beat from left to right. The keep/remove example is synthetic. Animation timing is illustrative and does not represent model latency. Gemini inference and cloud services need credentials and deployment; the offline release check does not call a model.</p>"
    },
    {
      "id": "revisions",
      "short": "Release safety",
      "title": "Approval belongs to one revision.",
      "description": "A changed handoff creates a new revision. An earlier approval cannot authorize the replacement.",
      "takeaway": "Only an approved, current revision is eligible for delivery.",
      "steps": [
        "Revision 1 is approved and can be released.",
        "Revision 2 changes the instruction; revision 1 becomes superseded.",
        "The reviewer rejects revision 2; both old packets stay held.",
        "The corrected revision 3 is approved and released."
      ],
      "nodes": [
        {
          "id": "v1",
          "x": 40,
          "y": 120,
          "w": 235,
          "h": 125,
          "title": "Revision 1",
          "subtitle": "APPROVED \u2192 SUPERSEDED",
          "type": "state",
          "step": 0,
          "detail": "The actual offline lifecycle check verifies that the old approval stops working."
        },
        {
          "id": "v2",
          "x": 370,
          "y": 120,
          "w": 235,
          "h": 125,
          "title": "Revision 2",
          "subtitle": "CONFLICT \u2192 REJECTED",
          "type": "boundary",
          "step": 1,
          "detail": "Rejected and superseded packets return HTTP 409 at the release boundary."
        },
        {
          "id": "v3",
          "x": 700,
          "y": 120,
          "w": 235,
          "h": 125,
          "title": "Revision 3",
          "subtitle": "CORRECTED + APPROVED",
          "type": "state",
          "step": 3,
          "detail": "The correction is a child revision in the same task lineage."
        },
        {
          "id": "receiver",
          "x": 700,
          "y": 350,
          "w": 235,
          "h": 125,
          "title": "Receiving agent",
          "subtitle": "CURRENT RELEASE ONLY",
          "type": "actor",
          "step": 3,
          "detail": "The API returns only the eligible current revision."
        }
      ],
      "edges": [
        {
          "from": "v1",
          "to": "v2",
          "step": 1,
          "flow": [
            1
          ],
          "label": "REVISES",
          "type": "boundary"
        },
        {
          "from": "v2",
          "to": "v3",
          "step": 3,
          "flow": [
            3
          ],
          "label": "CORRECTS",
          "type": "process"
        },
        {
          "from": "v3",
          "to": "receiver",
          "step": 3,
          "flow": [
            3
          ],
          "label": "RELEASE",
          "type": "process"
        }
      ],
      "sources": [
        "code",
        "deploy"
      ],
      "notes": "<p>A changed handoff creates a new revision. An earlier approval cannot authorize the replacement. Only an approved, current revision is eligible for delivery.</p><p>Follow each numbered beat from left to right. The keep/remove example is synthetic. Animation timing is illustrative and does not represent model latency. Gemini inference and cloud services need credentials and deployment; the offline release check does not call a model.</p>"
    },
    {
      "id": "cloud",
      "short": "Google Cloud",
      "title": "One gate, deployable on Google Cloud.",
      "description": "Deployment architecture supported by the repository. These cloud services require configuration; this walkthrough does not claim a live GCP deployment.",
      "takeaway": "The cloud deployment preserves the same review and release boundary.",
      "steps": [
        "Firebase Hosting and Auth can front the review desk.",
        "Cloud Run serves the Python API and enforces review access.",
        "Gemini reviews the handoff; Firestore stores revisions and approved memory.",
        "Optional Cloud Storage evidence and BigQuery aggregates support audit workflows."
      ],
      "nodes": [
        {
          "id": "firebase",
          "x": 30,
          "y": 80,
          "w": 235,
          "h": 125,
          "title": "Firebase",
          "subtitle": "HOSTING + AUTH \u00b7 OPTIONAL",
          "type": "actor",
          "step": 0,
          "detail": "Configured user and reviewer allowlists protect access."
        },
        {
          "id": "run",
          "x": 370,
          "y": 80,
          "w": 235,
          "h": 125,
          "title": "Cloud Run",
          "subtitle": "REVIEW + RELEASE API",
          "type": "process",
          "step": 1,
          "detail": "The existing Dockerfile and cloudbuild.yaml provide the deployment path."
        },
        {
          "id": "gemini",
          "x": 700,
          "y": 80,
          "w": 235,
          "h": 125,
          "title": "Gemini",
          "subtitle": "MODEL + EMBEDDINGS",
          "type": "process",
          "step": 2,
          "detail": "Model availability and credentials must be verified in the target account."
        },
        {
          "id": "store",
          "x": 370,
          "y": 350,
          "w": 235,
          "h": 125,
          "title": "Firestore",
          "subtitle": "REVISIONS + VECTOR MEMORY",
          "type": "state",
          "step": 2,
          "detail": "Approved memory uses a configured embedding model and matching index; local mode uses SQLite."
        },
        {
          "id": "audit",
          "x": 700,
          "y": 350,
          "w": 235,
          "h": 125,
          "title": "Cloud Storage / BQ",
          "subtitle": "OPTIONAL EVIDENCE / EXPORT",
          "type": "state",
          "step": 3,
          "detail": "Evidence archive and aggregate export are optional, not a prerequisite for release."
        }
      ],
      "edges": [
        {
          "from": "firebase",
          "to": "run",
          "step": 1,
          "flow": [
            1
          ],
          "label": "AUTHENTICATED",
          "type": "process"
        },
        {
          "from": "run",
          "to": "gemini",
          "step": 2,
          "flow": [
            2
          ],
          "label": "REVIEW",
          "type": "process"
        },
        {
          "from": "run",
          "to": "store",
          "step": 2,
          "flow": [
            2
          ],
          "label": "PERSIST",
          "type": "process"
        },
        {
          "from": "run",
          "to": "audit",
          "step": 3,
          "flow": [
            3
          ],
          "label": "OPTIONAL",
          "type": "process"
        }
      ],
      "sources": [
        "code",
        "deploy"
      ],
      "notes": "<p>Deployment architecture supported by the repository. These cloud services require configuration; this walkthrough does not claim a live GCP deployment. The cloud deployment preserves the same review and release boundary.</p><p>Follow each numbered beat from left to right. The keep/remove example is synthetic. Animation timing is illustrative and does not represent model latency. Gemini inference and cloud services need credentials and deployment; the offline release check does not call a model.</p>"
    },
    {
      "id": "proof",
      "short": "Prototype proof",
      "title": "The gate has a repeatable check.",
      "description": "The offline release lifecycle was executed in the actual review desk. It exercises storage and release policy without a Gemini call.",
      "takeaway": "Semantic model quality still needs live evaluation; the release lifecycle is independently testable.",
      "steps": [
        "Approve revision 1 and verify it releases.",
        "Change the instruction and verify the old approval stops working.",
        "Reject the conflict, approve the correction, and verify only revision 3 releases."
      ],
      "nodes": [
        {
          "id": "test",
          "x": 40,
          "y": 170,
          "w": 235,
          "h": 125,
          "title": "Offline check",
          "subtitle": "DISPOSABLE SQLITE DATABASE",
          "type": "process",
          "step": 0,
          "detail": "Run Tools \u2192 Test release flow offline, or release_check.run_check()."
        },
        {
          "id": "checks",
          "x": 370,
          "y": 170,
          "w": 235,
          "h": 125,
          "title": "5 checks passed",
          "subtitle": "ACTUAL PROTOTYPE RESULT",
          "type": "state",
          "step": 1,
          "detail": "Captured in docs/assets/release-proof.jpg and release-check.json."
        },
        {
          "id": "boundary",
          "x": 700,
          "y": 170,
          "w": 235,
          "h": 125,
          "title": "Release boundary",
          "subtitle": "CURRENT + APPROVED",
          "type": "boundary",
          "step": 2,
          "detail": "The automated offline suite also passed 32 tests on this submission checkout."
        }
      ],
      "edges": [
        {
          "from": "test",
          "to": "checks",
          "step": 1,
          "flow": [
            1
          ],
          "label": "EXECUTED",
          "type": "process"
        },
        {
          "from": "checks",
          "to": "boundary",
          "step": 2,
          "flow": [
            2
          ],
          "label": "VERIFIED",
          "type": "process"
        }
      ],
      "sources": [
        "code",
        "deploy"
      ],
      "notes": "<p>The offline release lifecycle was executed in the actual review desk. It exercises storage and release policy without a Gemini call. Semantic model quality still needs live evaluation; the release lifecycle is independently testable.</p><p>Follow each numbered beat from left to right. The keep/remove example is synthetic. Animation timing is illustrative and does not represent model latency. Gemini inference and cloud services need credentials and deployment; the offline release check does not call a model.</p>"
    }
  ]
};
